---
layout: post
published: true
author:
- Maksim Levental
excerpt_separator: <!--more-->
title: The Zen of GPU
tags: [gpu, metal, performance]
measure: 920px
---

**TL;DR**: GPUs achieve high throughput by hiding memory latency by using many "in flight" warps/waves/simdgroups.
<!--more-->

GPUs are notoriously tough to program, probably for many reasons: the algorithms which are ported to GPU are themselves difficult to understand, 
the programming model is weird ("WTF is SIMT??? Don't we already have SIMD???"), 
there's some kind of weird pseudo-spatial hierarchy to consider ("WTF is a warp, block, grid...???"), there are memory hierarchies to consider,
there are also now even further specialized coprocessors you have to wrestle with (tensor cores), bank conflicts, predicated execution, memory coalescing, swizzle patterns, warp specialization, blah blah blah.
You start to get the feeling "the man" doesn't actually *want* you to program these things... And yet people do learn how to program them!

I claim the core of the GPU programming model is not actually that difficult to understand and everything else is sugar on top[^1].
The TL;DR above kind of alludes to what I believe is the core of the GPU programming model: for maximum performance (i.e., throughput because GPUs are designed to have high throughput) 
GPU programs need to be designed such that the latency of a memory load can be "hidden", i.e., meaningful work can continue (instead of stalled) while the data is being loaded from memory.
I'll explain who does the work and who stalls and which memory below but that's the core idea.

# Disclaimer

1. The words here are all mine (for better or worse) but the diagrams and the code is Claude (but I've read/reviewed all the code).
2. I'm going to drift between the various conventions for warp/wave/simdgroup and block/workgroup/threadgroup. I'm sorry for the confusion it causes but it's not my fault: blame the vendors for not settling on a common set of terms.
   3. simdgroup/threadgroup is Apple nomenclature and it's actually better than Nvidia and AMD but who cares about Apple right? right?

# Prologue

A GPU core is fundamentally a vector processor; it has a 32-lane wide (usually) vector ALU and a vector register file, it has a PC register, it has access to bulk memory (multiple kinds) mediated by a cache hierarchy. 
It also has a scheduler which schedules and "deschedules" _hardware threads_.
These hardware threads are not like OS threads; the most important difference is they share the registers on the core (more on this in the next section). 
The programming model which describes how one programs a GPU is called Single Instruction Multiple Threads (SIMT) **BUT NOTE THE T IN SIMT IS NOT THE AFOREMENTIONED HARDWARE THREAD**.
**The zeroth thing you have to understand** is that the SIMT model is bullshit. SIMT was invented by someone[^3] but was popularized by Nvidia in order to 
convince/persuade/trick people into believing that writing GPU programs would be as simple as writing single threaded CPU programs.
The SIMT model goes something like this: you write single-threaded code, and it is automatically executed simultaneously across 32 threads, a grouping called a warp/simdgroup/wave. **That warp** is the aforementioned hardware thread.
I argue it's bullshit because 
1. It's a play on [Flynn's taxonomy](https://en.wikipedia.org/wiki/Flynn's_taxonomy) which doesn't fit (the taxonomy is about instruction/unit-of0work not instruction/unit-of-worker);
2. If you try to naively write GPU programs as if they were *just* single-threaded CPU programs you're going to have a bad time; conditionals, branches, arbitrary reads/writes to device memory will give you runtime performance which is not just on par with CPU code but worse!

   <img style="display:block; margin:auto;" src="{{ "/images/gpu-latency-hiding/badtime.jpg" | absolute_url }}">

I claim the fundamental unit of "worker" is the entire warp, i.e., the actual hardware thread.
Why? Because each fake "thread" in SIMT doesn't behave in almost any sense like a conventional OS thread[^4].
So really if I had my way (like how some people can rename bodies of water willy-nilly \*cough\* \*cough\*) I would unify warp/wave/simdgroup as just _thread_ and explain things in terms of exactly the kinds of threading patterns you'd be familiar with if you've ever written multithreaded code.
But alas I do not have the power to rename bodies of water or GPU concepts so we'll stick with warp/wave/simdgroup **but with the enlightened understanding** that these groupings (ideally) constitute a single unit of work.

# Thinking in terms of hardware threads

Assuming you're now enlightened, what are the implications for the GPU programming model?
The most immediate concept which becomes simpler is memory latency hiding: if you schedule multiple hardware threads on a single GPU core which "stall" on loads from memory (effectively I/O) then you can increase the throughput of your overall program.
And that is indeed exactly the purpose/goal of launching multiple simdgroups per core: multiple simdgroups executing the same instructions will be alternatingly deactivated/descheduled to wait for the result of a load and then reactivated/rescheduled when the load completes (it's not actually exactly at the load but first use, see below). 

Let's walk through a simple "chunked add" kernel example: 

```metal
#include <metal_stdlib>
using namespace metal;

// Each simdgroup owns a contiguous chunk of `chunk` elements, of n total elements in the vector, 
// and walks it 32 elements (one per lane) at a time loading, adding, storing.
kernel void vadd_chunked(device const float *a [[buffer(0)]],
                         device const float *b [[buffer(1)]],
                         device float *c       [[buffer(2)]],
                         constant uint &chunk  [[buffer(3)]],
                         uint sg       [[simdgroup_index_in_threadgroup]],
                         uint sgs      [[simdgroups_per_threadgroup]],
                         uint tg       [[threadgroup_position_in_grid]],
                         uint lane     [[thread_index_in_simdgroup]]) {
  // which chunk this simdgroup (hardware thread) owns
  uint base = (tg * sgs + sg) * chunk;
  for (uint i = lane; i < chunk; i += 32) {
    uint el_idx = base + i;
    float x = a[el_idx];   // issue load: one element per lane for 32 lanes
    float y = b[el_idx];   // independent of x, so both loads are in flight
    c[el_idx] = x + y;     // first use of x and y: the simdgroup stalls here
  }                        // until both lines arrive (hundreds of ns)
}
```

Note, the simdgroup doesn't stall when the loads are issued but when the results are first used[^5].

Let's say `a`, `b`, `c` are 512 elements; if we sweep number of `simdgroups = 1, 2, 4` (and correspondingly adjust the `chunk = 512, 256, 128`) this is what each simdgroup loads:

<img style="display:block; margin:auto;" src="{{ "/images/gpu-latency-hiding/ownership.svg" | absolute_url }}">

Each loop iteration is one simdgroup reading 128 contiguous bytes (32 lanes × 4 bytes) of `a` and one of `b`.
With one simdgroup on the core, the core has nothing to issue after the stall, for the whole round trip of every iteration.
With two, while simdgroup `0` is stalled waiting on its loads, the scheduler issues simdgroup `1`'s loads, so two iterations' worth of loads are in flight at once:

<img style="display:block; margin:auto;" src="{{ "/images/gpu-latency-hiding/timeline.svg" | absolute_url }}">

This is latency hiding: the run finishes in 256, 132 and 76 instruction slots/steps as a function of the number of simdgroups available to do useful work while others are stalled waiting for memory loads.

## WTF is a block/threadgroup/workgroup

Okay so a warp/simdgroup is effectively a vector unit of work that's simple enough to understand but what is a block/threadgroup? 
It's a grouping of warps but why would you want to do this?
The threadgroup is a programming unit: it's the scope for threadgroup memory and barriers.
Threadgroup memory (on most GPUs) is a small, fast, on-chip memory that a kernel manages explicitly. 
It's allocated per threadgroup on the core (each resident threadgroup gets its own, which only it can see) and shared by all simdgroups in that threadgroup, which means reads/writes need to be synchronized (hence barriers).

A simple reduction tree example; each simdgroup sums across its lanes[^shuffle], then the result is stored in threadgroup memory, and finally (after synchronization) the threadgroup's results are summed (and returned):

```metal
#include <metal_stdlib>
using namespace metal;

// Sum each threadgroup's slice of `in` into one value per threadgroup.
// Lanes *within* a simdgroup can exchange values directly (shuffles), but
// *across* simdgroups the only way to share data is threadgroup memory.
// (Assumes the threadgroup size is a multiple of 32, so every lane is active.)

kernel void tg_sum(device const float *in [[buffer(0)]],
                   device float *partial  [[buffer(1)]],
                   uint tid  [[thread_position_in_grid]],
                   uint tg   [[threadgroup_position_in_grid]],
                   uint sg   [[simdgroup_index_in_threadgroup]],
                   uint sgs  [[simdgroups_per_threadgroup]],
                   uint lane [[thread_index_in_simdgroup]]) {
  // Butterfly reduction across the 32 lanes of the simdgroup: at each step
  // every lane adds its partner's value (from lane index ^ mask) to its own, so after
  // log2(32) = 5 steps every lane holds the sum of all 32. simd_shuffle_xor is
  // a direct register-to-register exchange between lanes; no memory involved.
  float s = in[tid];
  for (ushort mask = 16; mask > 0; mask /= 2)
    s += simd_shuffle_xor(s, mask);

  threadgroup float sg_sums[32];        // one slot per simdgroup (at most 1024 / 32)
  if (lane == 0)                        // every lane has the sum; one write is enough
    sg_sums[sg] = s;                    // each simdgroup publishes its partial sum

  // Wait until *every* simdgroup in the threadgroup has written its slot.
  threadgroup_barrier(mem_flags::mem_threadgroup);

  if (sg == 0) {                        // simdgroup 0 gathers everyone's partials
    float t = lane < sgs ? sg_sums[lane] : 0.0f;
    for (ushort mask = 16; mask > 0; mask /= 2)  // same butterfly, over the partials
      t += simd_shuffle_xor(t, mask);
    if (lane == 0)
      partial[tg] = t;
  }
}
```

<img style="display:block; margin:auto;" src="{{ "/images/gpu-latency-hiding/reduction.svg" | absolute_url }}">

Without threadgroup memory, the simdgroups couldn't "share" results.
Without the barrier, simdgroup `0` could read `sg_sums` before the other simdgroups have written to it: they're scheduled independently, so nothing orders their writes before its reads.

# How is all this different from an SMT CPU?

Filling a stalled thread's idle issue slots with another thread's instructions isn't GPU-exclusive: CPUs with SMT (simultaneous multithreading, a.k.a. Hyper-Threading) keep a few hardware threads resident per core (2 on most x86 cores) and issue from whichever has work ready, even from several in the same cycle.
What differs is the cost of a context.
A GPU core keeps dozens of simdgroups resident by carving their registers out of one large register file, so switching is free and can happen every cycle.
On the other hand, a CPU has resources for renaming, reorder buffers, branch prediction, and cache, all of which buy single-thread latency, and so it can't afford more than a handful of resident contexts per core.
So the fundamental split is that a CPU is **latency-optimized** and a GPU is **throughput-optimized**: the CPU spends transistors making a single thread finish as soon as possible, while the GPU demands that you expose the parallelism and spends the transistors on ALUs and registers instead, accepting that any individual thread is slow.

# Footnotes

[^1]: Maybe this is an exaggeration, but I do think once you have the basic mental model you can more easily incorporate the more complex features into that model.
[^3]: TIL: Wikipedia says it was first seen in [ILLIAC_IV](https://en.wikipedia.org/wiki/ILLIAC_IV).
[^4]: For example, each fake thread doesn't really have its own PC so _divergence_ is extremely expensive and typically leads to literally serialized execution. The vendors handle this differently at different points in history but overall the fact remains: as of 12/03/2026, there never have been 32 independent threads running simultaneously on GPU cores.
[^5]: Issuing a load doesn't block anything: the load unit takes the request, and the hardware just records that the load's _destination register_ is "pending" (the register's value isn't there yet). The classic mechanism for this is a **scoreboard**: a few bits of state per simdgroup tracking which registers have results still in flight. Before issuing an instruction, the scheduler checks its source registers against the scoreboard; if any are pending, that simdgroup isn't "ready" this cycle and the scheduler issues from another one instead. When the load's data comes back, it's written into the register, the pending bit is cleared, and the simdgroup becomes eligible again. How the dependency information is produced varies: some designs track it entirely in hardware, while AMD has the compiler insert explicit `s_waitcnt` instructions that wait until the number of outstanding memory operations drops below a count, and NVIDIA encodes stall counts and dependency-barrier indices in control bits alongside each instruction. Either way, the wait sits at the first _use_ of the loaded value, not at the load itself, which is what lets a simdgroup issue several independent loads back to back before it has to wait for any of them.
[^shuffle]: `simd_shuffle_xor(x, mask)` returns, to each lane, a copy of `x` from lane `my_lane ^ mask`. It looks like a swap because `xor` with a fixed mask is its own inverse: if lane `i` reads from `j = i ^ mask` then `j` reads from `i`, so the lanes split into pairs that receive each other's values. 
