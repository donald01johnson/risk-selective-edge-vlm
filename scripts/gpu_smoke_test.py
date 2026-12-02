import platform, torch

print("Python:", platform.python_version())
print("PyTorch:", torch.__version__)
print("CUDA build:", torch.version.cuda)
print("CUDA available:", torch.cuda.is_available())
assert torch.cuda.is_available(), "CUDA not available"

p = torch.cuda.get_device_properties(0)
print("GPU:", p.name)
print("Compute capability:", f"{p.major}.{p.minor}")
print("VRAM (GB):", round(p.total_memory / 1024**3, 2))
print("Arch list:", torch.cuda.get_arch_list())

# Real kernel execution, not just device detection
a = torch.randn(4096, 4096, device="cuda", dtype=torch.float16)
b = torch.randn(4096, 4096, device="cuda", dtype=torch.float16)
c = a @ b
torch.cuda.synchronize()
print("fp16 matmul OK, mean:", c.float().mean().item())

x = torch.randn(1, 3, 224, 224, device="cuda")
conv = torch.nn.Conv2d(3, 16, 3).cuda()
print("conv OK, output:", tuple(conv(x).shape))
print("Peak memory (MB):", round(torch.cuda.max_memory_allocated() / 1024**2, 1))
