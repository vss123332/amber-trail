import torch,torch.nn as nn
def block(i,o,s=1,d=1):return nn.Sequential(nn.Conv2d(i,o,3,s,d,d,bias=False),nn.BatchNorm2d(o),nn.ReLU(inplace=True))
class Finder(nn.Module):
    # output at 1/8 scale: token logit, x offset, y offset
    def __init__(s):
        super().__init__()
        s.body=nn.Sequential(block(3,16,2),block(16,32,2),block(32,32),block(32,64,2),block(64,64),block(64,64,1,2),block(64,64),nn.Conv2d(64,3,1))
        nn.init.constant_(s.body[-1].bias,0);s.body[-1].bias.data[0]=-4.
    def forward(s,x):return s.body(x)
def export(m,shape,path):
    # The exporter's last step only needs the onnx package for custom functions, which these nets do not use.
    from torch.onnx._internal.torchscript_exporter import onnx_proto_utils as p
    p._add_onnxscript_fn=lambda b,_:b
    torch.onnx.export(m.eval(),torch.zeros(shape),path,dynamo=False,input_names=['x'],output_names=['y'],opset_version=13)
