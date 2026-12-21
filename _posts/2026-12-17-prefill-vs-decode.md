---
layout: post
published: true
author:
- Maksim Levental
excerpt_separator: <!--more-->
title: Why prefill is compute bound and decode is memory bound
tags: [gpu, metal, performance, llm]
measure: 920px
---

**TL;DR**: It's because prefill already has high data reuse and decode doesn't!
<!--more-->

Everywhere you look the people agree: "Prefill is compute bound! Decode is memory bound!"
It's not even up for debate - it's a foregone conclusion!

<img style="display:block; margin:auto;" src="{{ "/images/prefill-vs-decode/restricted-item-but-why-picture-the-ryan-reynolds-gif-here-v0-n5dgwwsel0ge1.gif" | absolute_url }}">

First of all, what are we even talking about here? We're talking about the prefill and decode _phases_ of LLM inference.
Right away your spidey sense should be tingling because we haven't specified which LLM, nor which inference stack. 
How is it possible that across all LLMs and all inference engines these two properties hold? 
Aren't there tons of different LLM architectures? 
Aren't there tons of different implementations of both the layers/units and the inference pipelines?
The fact is while this mantra generally bears out, the reasons are nuanced.

# Prefill and Decode (and K/V cache)

What _are_ the prefill and decode phases of LLM inference and how do they differ?
The prefill phase is the forward pass[^firstpass] through the LLM network applied to your prompt (it produces the first output token).
It's called "prefill" because everyone uses K/V caching[^kvcache] and so it "fills" the K/V cache. 
This kind of already reveals that at least prefill isn't completely without assumptions (you're using a K/V cache).
The decode phase, which follows the prefill phase, is a loop which:
1. appends one token (the one just sampled) to the current accumulated prompt;
2. runs the new (extended by one token) prompt through the network;
3. samples the next token (the loop repeats until a stop token is generated/sampled or a length limit is reached).

Note, if you're not using a K/V cache there's actually little difference between "prefill" and "decode"[^trivialprefill] except in the input size. Ok how does a K/V cache change things? First what is a K/V cache? The most important layer/unit in the transformer architecture is **attention**:

$$
\mathrm{Attention}(Q, K, V) = \mathrm{softmax}\!\left(\frac{Q K^\top}{\sqrt{d_N}} + M\right) V,
\qquad Q = X W_Q,\; K = X W_K,\; V = X W_V
$$

where $X \in \mathbb{R}^{T \times D}$ holds the $T$ tokens' embeddings (one row per token), $W_Q, W_K, W_V \in \mathbb{R}^{D \times d_N}$ are the learned projections (this is one attention head, a model with $N$ heads runs $N$ of these side by side, each with its own projections, and typically $d_N = D / N$ is the per-head dimension), and $M$ is the causal mask:

$$
M_{ij} = \begin{cases} 0 & j \le i \\ -\infty & j > i \end{cases}
$$

i.e. token $i$ can only attend to tokens $j \le i$. For the next token $t$ (one row vector $x_t \in \mathbb{R}^{1 \times D}$), that's:

$$
q_t = x_t W_Q, \qquad k_t = x_t W_K, \qquad v_t = x_t W_V
$$

$$
K_{1:t} = \begin{bmatrix} K_{1:t-1} \\ k_t \end{bmatrix}, \qquad
V_{1:t} = \begin{bmatrix} V_{1:t-1} \\ v_t \end{bmatrix}
$$

$$
o_t = \mathrm{softmax}\!\left(\frac{q_t K_{1:t}^\top}{\sqrt{d_N}}\right) V_{1:t} \;\in\; \mathbb{R}^{1 \times d_N}
$$

No mask is needed (the new token is last, so it may attend to everything), and $K_{1:t-1}$, $V_{1:t-1}$ are exactly the rows computed at previous steps so they can be cached (that's the **K/V cache**).
Notice only $q_t$ appears, never an earlier query. Later tokens read everyone's keys and values but only their own query, which is why only keys and values are cached and not queries as well.

<img style="display:block; margin:auto;" src="{{ "/images/prefill-vs-decode/kvcache.svg" | absolute_url }}">

So prefill is dominated by GEMM and decode is dominated by GEMV[^gemmgemv].

# Arithmetic Intensity of GEMM and GEMV

The **arithmetic intensity** of a kernel is the number of FLOPs it does per byte it moves to or from memory.

Take a linear layer $Y = X W$ with $X \in \mathbb{R}^{T \times D}$ (one row per token), $W \in \mathbb{R}^{D \times F}$ and $Y \in \mathbb{R}^{T \times F}$, and implement it as the textbook triple loop:

```python
for t in range(T):          # each token (row of X)
    for f in range(F):      # each output feature (column of W)
        acc = 0
        for d in range(D):  # dot product along the shared dimension
            acc += X[t][d] * W[d][f]   # 2 loads, 1 multiply, 1 add (2 FLOPs)
        Y[t][f] = acc                  # 1 store
```

The innermost statement runs $T \cdot D \cdot F$ times, so the FLOP count is

$$
\text{FLOPs} = 2TDF.
$$

The byte count depends on where the loads are served from. If every load in the loop actually comes from DRAM, then in fp16 (2 bytes per element) we move $2 \cdot 2TDF$ bytes for the loads plus $2TF$ for the stores, and

$$
I_{\text{naive}} = \frac{2TDF}{4TDF + 2TF} \approx \frac{1}{2} \;\text{FLOPs/byte}
$$


But that's a property of the implementation, not of the problem per se. Look at what the loop actually loads:
$W[d][f]$ doesn't depend on $t$, so the same weight is loaded again for every one of the $T$ tokens; likewise $X[t][d]$ doesn't depend on $f$, so the same activation is loaded again for every one of the $F$ output features.
If instead every element were moved between DRAM and the chip exactly once (read $X$ and $W$ once, write $Y$ once), the byte count would be $2(TD + DF + TF)$ and

$$
I_{\text{GEMM}} = \frac{2TDF}{2(TD + DF + TF)} \;\approx\; T \;\text{FLOPs/byte, when } T \ll D, F.
$$

```python
Xs = load(X)               # T*D elements: DRAM -> on-chip, once
Ws = load(W)               # D*F elements: DRAM -> on-chip, once
Ys = zeros(T, F)           # accumulate on-chip
for t in range(T):
    for f in range(F):
        for d in range(D):
            Ys[t][f] += Xs[t][d] * Ws[d][f]   # on-chip only: no DRAM traffic
store(Y, Ys)               # T*F elements: on-chip -> DRAM, once
```


Setting $T = 1$ gives you the structure of a GEMV, i.e., the outer loop runs once, so no weight gets reused. 
The naive count gives $\approx 1/2$ and the ideal count gives

$$
I_{\text{GEMV}} = \frac{2DF}{2(D + DF + F)} \;\approx\; 1 \;\text{FLOP/byte}.
$$

So for GEMM there's about a factor of ~2T (½ vs. T) between the naive implementation and the ideal implementation. 
This "headroom" can be improved/closed via data reuse.
That's why in general GEMM (and therefore prefill) is compute bound: **typical performant implementations get enough data reuse (using caches, threadgroup memory, and tiling) to clear the hardware's balance[^machinebalance] between compute and bandwidth, and thus the only thing which can further improve their performance is faster/better/more compute (ALUs)**.
For a GEMV there's no reuse to exploit, because every weight is used exactly once and therefore improving performance requires improving/increasing memory bandwidth.

# Where the GEMM reuse comes from (tiling)

<style>
  /* simdgroup chips, matching the quadrant colors in the tiling figure */
  .sg { color: #0b0b0b; padding: 0 0.25em; border-radius: 3px; white-space: nowrap; }
  .sg0 { background: #2a78d6; } .sg1 { background: #eb6834; }
  .sg2 { background: #1baf7a; } .sg3 { background: #eda100; }
</style>

Look at the naive matmul's inner loop nest: $Y[t][f] \mathrel{+}= X[t][d] \cdot W[d][f]$.
Every $W[d][f]$ is used by all $T$ rows of $X$, and every $X[t][d]$ is used by all $F$ columns of $W$.
That's reuse which is readily available. 
The naive kernel (one thread per output, each loading its own row of $X$ and column of $W$ straight from device memory) uses none of it, i.e., each output's thread reloads the same $W$ elements that its neighbors are also loading.
The standard fix is **tiling**: a threadgroup computes a $B_T \times B_F$ tile of $Y$, and steps over $D$ in chunks of $B_D$.
At each step it cooperatively loads a $B_T \times B_D$ slab of $X$ and a $B_D \times B_F$ slab of $W$ into threadgroup memory *once*, then every simdgroup in the threadgroup reads those slabs as many times as it needs.


Concretely, split the $X$ slab into its top and bottom $16 \times 16$ chunks $[X_a, X_b]$ and the $W$ slab into its left and right chunks $[W_a, W_b]$. 
One step of the tile update is then

$$
\begin{bmatrix} Y_{aa} & Y_{ab} \\ Y_{ba} & Y_{bb} \end{bmatrix}
\mathrel{+}=
\begin{bmatrix} X_a \\ X_b \end{bmatrix}
\begin{bmatrix} W_a & W_b \end{bmatrix}
=
\begin{bmatrix} X_a W_a & X_a W_b \\ X_b W_a & X_b W_b \end{bmatrix}
$$

where the quadrants $Y_{aa}, Y_{ab}, Y_{ba}, Y_{bb}$ belong to <span class="sg sg0">SG0</span>, <span class="sg sg1">SG1</span>, <span class="sg sg2">SG2</span> and <span class="sg sg3">SG3</span> respectively.
Each $X$ chunk appears in two products ($X_a$ in <span class="sg sg0">SG0</span>'s and <span class="sg sg1">SG1</span>'s, $X_b$ in <span class="sg sg2">SG2</span>'s and <span class="sg sg3">SG3</span>'s) and so does each $W$ chunk ($W_a$ in <span class="sg sg0">SG0</span>'s and <span class="sg sg2">SG2</span>'s, $W_b$ in <span class="sg sg1">SG1</span>'s and <span class="sg sg3">SG3</span>'s), so every chunk is read by two simdgroups (the slab itself is loaded from device memory only once).

<img style="display:block; margin:auto; width:100%;" src="{{ "/images/prefill-vs-decode/tiling.svg" | absolute_url }}">

Down at the level of individual elements, each $X[t][d]$ in the slab multiplies all $B_F = 32$ weights $W[d][f_0], \ldots, W[d][f_0 + 31]$ in its row of the $W$ slab, and each $W[d][f]$ multiplies all $B_T = 32$ activations $X[t_0][d], \ldots, X[t_0 + 31][d]$ in its column of the $X$ slab.
So per step the threadgroup loads $(B_T + B_F) B_D$ elements and does $2 B_T B_F B_D$ FLOPs:

$$
I_{\text{tile}} = \frac{2 B_T B_F B_D}{(B_T + B_F) B_D} = \frac{2 B_T B_F}{B_T + B_F} = 32 \;\text{FLOPs/element} = 16 \;\text{FLOPs/byte (fp16)}.
$$

Here's a minimal Metal kernel that does exactly that, with $B_T = B_F = 32$, $B_D = 16$, and four simdgroups per threadgroup:

```metal
#include <metal_stdlib>
using namespace metal;

// Y[T, F] = X[T, D] @ W[D, F], all row-major.
// One threadgroup = 4 simdgroups (128 threads, dispatched as SIMD_W x N_SG) computes a 32x32 tile of Y;
// each simdgroup owns a 16x16 quadrant of that tile, i.e. a 2x2 grid of 8x8 accumulators.
// fp16 inputs and output, fp32 accumulation. Assumes T, F are multiples of 32 and D a multiple of 16.
constant constexpr uint BT = 32, BF = 32, BD = 16;
constant constexpr uint SIMD_W = 32, N_SG = 4;   // dispatch as SIMD_W x N_SG threads: one simdgroup per row

kernel void gemm_tiled(device const half *X  [[buffer(0)]],
                       device const half *W  [[buffer(1)]],
                       device half *Y        [[buffer(2)]],
                       constant uint &D      [[buffer(3)]],
                       constant uint &F      [[buffer(4)]],
                       uint2 tg  [[threadgroup_position_in_grid]],
                       uint sg   [[simdgroup_index_in_threadgroup]],
                       uint2 lid [[thread_position_in_threadgroup]]) {
  threadgroup half Xs[BT][BD];    // 32x16 slab of X
  threadgroup half Ws[BD][BF];    // 16x32 slab of W
  threadgroup float Ys[BT][BF];   // fp32 staging for the finished 32x32 tile of Y

  uint t0 = tg.y * BT, f0 = tg.x * BF;          // this threadgroup's tile of Y
  uint st = (sg / 2) * 16, sf = (sg % 2) * 16;  // this simdgroup's quadrant

  simdgroup_float8x8 acc[2][2];
  for (uint i = 0; i < 2; i++)
    for (uint j = 0; j < 2; j++)
      acc[i][j] = make_filled_simdgroup_matrix<float, 8, 8>(0.f);   // acc[i][j] = 0

  for (uint d0 = 0; d0 < D; d0 += BD) {
    // All 128 threads together copy each slab from device memory
    // into threadgroup memory, every element exactly once.
    // The 128 threads form a SIMD_W x N_SG grid (lid.x = lane, lid.y = simdgroup), i.e., each
    // simdgroup loads one row, then all of them move down N_SG rows.
    
    // Xs[:, :] = X[t0 : t0 + BT, d0 : d0 + BD]
    for (uint r = lid.y; r < BT; r += N_SG)      // 32 rows x 16 cols of X
      for (uint c = lid.x; c < BD; c += SIMD_W)
        Xs[r][c] = X[(t0 + r) * D + d0 + c];
    // Ws[:, :] = W[d0 : d0 + BD, f0 : f0 + BF]
    for (uint r = lid.y; r < BD; r += N_SG)      // 16 rows x 32 cols of W
      for (uint c = lid.x; c < BF; c += SIMD_W)
        Ws[r][c] = W[(d0 + r) * F + f0 + c];
    threadgroup_barrier(mem_flags::mem_threadgroup);

    // Each simdgroup reads only its 16 rows of Xs and its 16 columns of Ws,
    // i.e. one 16x16 chunk of each slab, 8x8 at a time.
    for (uint dd = 0; dd < BD; dd += 8) {
      simdgroup_half8x8 a[2], b[2];
      // a[i] = Xs[st + 8*i : st + 8*i + 8, dd : dd + 8]
      for (uint i = 0; i < 2; i++)
        simdgroup_load(a[i], &Xs[st + 8 * i][dd], BD);
      // b[j] = Ws[dd : dd + 8, sf + 8*j : sf + 8*j + 8]
      for (uint j = 0; j < 2; j++)
        simdgroup_load(b[j], &Ws[dd][sf + 8 * j], BF);
      for (uint i = 0; i < 2; i++)        // each a[i] is used twice,
        for (uint j = 0; j < 2; j++)      // each b[j] is used twice
          simdgroup_multiply_accumulate(acc[i][j], a[i], b[j], acc[i][j]);   // acc[i][j] += a[i] @ b[j]
    }
    threadgroup_barrier(mem_flags::mem_threadgroup);  // don't overwrite slabs others are reading
  }

  // There's no direct fp32 -> fp16 conversion for simdgroup matrices, so each simdgroup
  // stages its fp32 quadrant in threadgroup memory and then all 128 threads convert and
  // write the whole tile out to Y (same access pattern as the slab loads).
  // Ys[st + 8*i : st + 8*i + 8, sf + 8*j : sf + 8*j + 8] = acc[i][j]
  for (uint i = 0; i < 2; i++)
    for (uint j = 0; j < 2; j++)
      simdgroup_store(acc[i][j], &Ys[st + 8 * i][sf + 8 * j], BF);
  threadgroup_barrier(mem_flags::mem_threadgroup);
  // Y[t0 : t0 + BT, f0 : f0 + BF] = half(Ys)
  for (uint r = lid.y; r < BT; r += N_SG)
    for (uint c = lid.x; c < BF; c += SIMD_W)
      Y[(t0 + r) * F + f0 + c] = half(Ys[r][c]);
}
```

Why all the 8s? 
Metal's `simdgroup_matrix` types (`simdgroup_float8x8`, `simdgroup_half8x8`, ...) are always $8 \times 8$ because that's the only shape the API exposes for matrix operations across a simdgroup.
A `simdgroup_float8x8` is held collectively by the simdgroup's 32 lanes (64 elements, so 2 per lane), and `simdgroup_multiply_accumulate` does one $8 \times 8 \times 8$ multiply-accumulate, i.e. $2 \cdot 8^3 = 1024$ FLOPs on two $8 \times 8$ inputs, as a single simdgroup-wide operation.
So everything above it is built out of $8 \times 8$ pieces, each simdgroup's $16 \times 16$ quadrant is a $2 \times 2$ grid of $8 \times 8$ accumulators, and the inner loop steps through the $B_D = 16$ slab in two steps of `dd += 8`.
It's also one more level of reuse, i.e., once `a[i]` and `b[j]` are in registers, every element of each is used 8 times inside a single multiply-accumulate.
(Other vendors' matrix units use different fixed shapes, but the idea is the same, the hardware works on small fixed-size tiles, and the kernel's tiles are built out of them.)

## Bonus: Triton

If the Metal kernel is too convoluted (no pun intended) here's a corresponding Triton kernel which implements the same tiled matmul; it should be simpler to understand because Triton's programming model is already at the tiling level (note: Triton doesn't support Apple so this is just for illustration):

```python
import triton
import triton.language as tl

@triton.jit
def gemm_tiled(X, W, Y, D, F,
               BT: tl.constexpr, BF: tl.constexpr, BD: tl.constexpr):
    # One program instance = one threadgroup = one BT x BF tile of Y.
    t = tl.program_id(1) * BT + tl.arange(0, BT)   # this tile's rows (of Y and X)
    f = tl.program_id(0) * BF + tl.arange(0, BF)   # this tile's columns (of Y and W)

    acc = tl.zeros((BT, BF), dtype=tl.float32)
    for d0 in range(0, D, BD):
        d = d0 + tl.arange(0, BD)
        x = tl.load(X + t[:, None] * D + d[None, :])   # Xs = X[t0 : t0 + BT, d0 : d0 + BD]
        w = tl.load(W + d[:, None] * F + f[None, :])   # Ws = W[d0 : d0 + BD, f0 : f0 + BF]
        acc += tl.dot(x, w)                            # acc += Xs @ Ws (fp16 in, fp32 accumulate)
    tl.store(Y + t[:, None] * F + f[None, :], acc.to(tl.float16))   # Y[t0 : t0 + BT, f0 : f0 + BF] = half(acc)

# Same shapes as the Metal kernel: 32x32 tiles of Y, stepping through D 16 at a time,
# 4 warps (= simdgroups) per program. X, W, Y are fp16 tensors.
# (Assumes T, F are multiples of 32 and D of 16.)
grid = (F // 32, T // 32)
gemm_tiled[grid](X, W, Y, D, F, BT=32, BF=32, BD=16, num_warps=4)
```

Note, everything the Metal kernel spells out by hand is automatically handled here by Triton, i.e., how the 4 warps split the tile, the cooperative loads into shared (threadgroup) memory, inserting the barriers, and lowering `tl.dot` to the hardware's matrix instructions.

# The roofline

"High intensity" and "low intensity" only mean something relative to the hardware.
Every processor has a **machine balance**: peak FLOP/s divided by peak memory bandwidth, i.e. how many FLOPs it can do in the time it takes to load one byte.
That gives the [roofline model](https://en.wikipedia.org/wiki/Roofline_model):

$$
\text{attainable FLOP/s} = \min\left(\text{peak FLOP/s},\; \text{bandwidth} \times I\right)
$$

If $I$ is below the machine balance, you run out of bandwidth before you run out of ALUs (memory bound); if it's above, the reverse (compute bound).

On the machine I'm writing this on, an M5 Max (40-core GPU)[^measure]:

* **bandwidth**: ~581 GB/s (a streaming-read kernel over a 1 GiB buffer);
* **peak**: ~64 TFLOP/s (the best fp16 `MPSMatrixMultiplication` over a sweep of large shapes);

so the machine balance is about **110 FLOPs/byte**.
I timed one fp16 linear layer with $D = F = 4096$ at three values of $T$, cycling through 32 different weight matrices (1 GiB in total) so that the weights actually come from DRAM, as they would in a real model:

<img style="display:block; margin:auto;" src="{{ "/images/prefill-vs-decode/roofline.svg" | absolute_url }}">

* **Prefill**, $T = 2048$: $I_{\text{GEMM}} \approx 1024 \gg 110$, and it runs at 64 TFLOP/s, i.e. at peak. Compute bound.
* **Decode**, $T = 1$: $I_{\text{GEMV}} \approx 1 \ll 110$, and it runs at 0.5 TFLOP/s: under 1% of peak, but 86% of what the bandwidth allows. Memory bound; the ALUs are idle more than 99% of the time.
* **Batched decode**, $T = 64$: batching $B$ requests stacks their row vectors into a $B \times D$ matrix, which turns the GEMV back into a GEMM with $I \approx B$. At $B = 64$ that's 32 TFLOP/s (still on the bandwidth slope, at 88% of it); you'd need a batch of ~120 to reach the roof on my machine.

A good sanity check is to forget FLOPs and just count bytes: a model with 8B parameters in fp16 is 16 GB of weights, and every decode step has to read all of them.
At 581 GB/s that's a hard ceiling of $581 / 16 \approx 36$ tokens/s at batch size 1, no matter how fast the GPU's ALUs are.

Finally, note that the roofline is about the intensity a kernel actually *achieves*, not the one the problem allows: $I_{\text{GEMM}} \approx T$ is a ceiling, and a GEMM kernel is only compute bound if its data reuse gets it past the machine balance.
The $32 \times 32$-tile kernel above achieves 16 FLOPs/byte, well below 110, so on its own it would still be memory bound. 
Production kernels like the one behind `MPSMatrixMultiplication` get past the balance with much bigger tiles and more work per simdgroup, but even a $128 \times 128$ tile only gives $2 \cdot 128 \cdot 128 / (128 + 128) = 128$ FLOPs/element, i.e. 64 FLOPs/byte in fp16, still below 110. 
The rest comes from the caches, i.e., neighboring threadgroups read the same slabs of $X$ and $W$, so much of their slab traffic is served from cache and never reaches DRAM.

# Footnotes

[^firstpass]: It's not always one pass. Some engines (as an optimization) use _chunked prefill_: a long prompt is split into chunks and processed over several forward passes.
[^trivialprefill]: I guess another way of saying this is if you're not using a K/V cache then you really only have one phase: prefill.
[^kvcache]: Key-Value cache: for every layer, the keys and values of every token processed so far, kept around so each decode step only has to compute them for the one new token. More on this below.
[^gemmgemv]: GEneral Matrix-Matrix multiplication, GEneral Matrix-Vector (multiplication).
[^machinebalance]: **machine balance**: peak FLOP/s divided by peak memory bandwidth, i.e. how many FLOPs the machine can do in the time it takes to load one byte. See [roofline below](#the-roofline)
[^measure]: The measurement script is [`measure.swift`](https://github.com/makslevental/makslevental.github.io/blob/master/assets/prefill-vs-decode/measure.swift); run it with `swift -O measure.swift`. All numbers are the best of several runs, timed with the command buffer's GPU start/end timestamps.
