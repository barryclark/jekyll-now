import Metal
import MetalPerformanceShaders

let dev = MTLCreateSystemDefaultDevice()!
let q = dev.makeCommandQueue()!
print("device:", dev.name)

// ---------- 1. read bandwidth ----------
let src = """
#include <metal_stdlib>
using namespace metal;
kernel void readbw(device const float4 *a [[buffer(0)]], device float *out [[buffer(1)]],
                   constant uint &n [[buffer(2)]],
                   uint gid [[thread_position_in_grid]], uint gsz [[threads_per_grid]]) {
  float4 s = 0;
  for (uint i = gid; i < n; i += gsz) s += a[i];
  out[gid] = s.x + s.y + s.z + s.w;
}
"""
let lib = try! dev.makeLibrary(source: src, options: nil)
let pso = try! dev.makeComputePipelineState(function: lib.makeFunction(name: "readbw")!)
let bytes = 1 << 30
let buf = dev.makeBuffer(length: bytes, options: .storageModePrivate)!
let nthreads = 1 << 20
let out = dev.makeBuffer(length: nthreads * 4, options: .storageModePrivate)!
var n = UInt32(bytes / 16)
var bestBW = 0.0
for _ in 0..<20 {
  let cb = q.makeCommandBuffer()!, e = cb.makeComputeCommandEncoder()!
  e.setComputePipelineState(pso); e.setBuffer(buf, offset: 0, index: 0); e.setBuffer(out, offset: 0, index: 1)
  e.setBytes(&n, length: 4, index: 2)
  e.dispatchThreads(MTLSize(width: nthreads, height: 1, depth: 1), threadsPerThreadgroup: MTLSize(width: 256, height: 1, depth: 1))
  e.endEncoding(); cb.commit(); cb.waitUntilCompleted()
  bestBW = max(bestBW, Double(bytes) / (cb.gpuEndTime - cb.gpuStartTime))
}
print(String(format: "read bandwidth: %.1f GB/s", bestBW / 1e9))

// ---------- helpers ----------
func mat(_ r: Int, _ c: Int) -> MPSMatrix {
  let d = MPSMatrixDescriptor(rows: r, columns: c, rowBytes: c * 2, dataType: .float16)
  return MPSMatrix(buffer: dev.makeBuffer(length: r * c * 2, options: .storageModePrivate)!, descriptor: d)
}
// time `reps` matmuls of (M x K) @ (K x N), cycling over `nW` distinct B matrices; returns best FLOP/s
func gemm(M: Int, K: Int, N: Int, nW: Int, reps: Int, trials: Int) -> Double {
  let A = mat(M, K), C = mat(M, N)
  let Bs = (0..<nW).map { _ in mat(K, N) }
  let mm = MPSMatrixMultiplication(device: dev, transposeLeft: false, transposeRight: false,
                                   resultRows: M, resultColumns: N, interiorColumns: K, alpha: 1, beta: 0)
  var best = 0.0
  for _ in 0..<trials {
    let cb = q.makeCommandBuffer()!
    for i in 0..<reps { mm.encode(commandBuffer: cb, leftMatrix: A, rightMatrix: Bs[i % nW], resultMatrix: C) }
    cb.commit(); cb.waitUntilCompleted()
    best = max(best, 2.0 * Double(M) * Double(K) * Double(N) * Double(reps) / (cb.gpuEndTime - cb.gpuStartTime))
  }
  return best
}

// ---------- 2. peak fp16 matmul throughput ----------
var peak = 0.0
for (M, K, N) in [(2048, 4096, 4096), (4096, 4096, 4096), (4096, 8192, 4096), (8192, 4096, 8192), (8192, 8192, 8192)] {
  let p = gemm(M: M, K: K, N: N, nW: 1, reps: 16, trials: 5)
  print(String(format: "  %dx%dx%d: %.2f TFLOP/s", M, K, N, p / 1e12))
  peak = max(peak, p)
}
print(String(format: "peak fp16 matmul: %.2f TFLOP/s", peak / 1e12))
print(String(format: "machine balance: %.0f FLOPs/byte", peak / bestBW))

// ---------- 3. linear layer D = F = 4096, 32 distinct weight matrices (1 GiB) ----------
let D = 4096, F = 4096
for T in [1, 64, 2048] {
  let fl = gemm(M: T, K: D, N: F, nW: 32, reps: 64, trials: 5)
  let I = Double(T * D * F) / Double(T * D + D * F + T * F)     // 2TDF / 2(TD+DF+TF)
  print(String(format: "T=%4d: I=%.1f FLOPs/byte, achieved %.2f TFLOP/s, effective BW %.1f GB/s",
               T, I, fl / 1e12, fl / I / 1e9))
}
