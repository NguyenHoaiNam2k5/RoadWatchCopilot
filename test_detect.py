import torch
from ultralytics.nn.modules.head import Detect

detect = Detect(nc=4, ch=[384])
detect.eval()
x = [torch.randn(2, 384, 80, 80)]
out = detect(x)
print(type(out))
if isinstance(out, tuple):
    print("Tuple of length:", len(out))
    print(out[0].shape)
