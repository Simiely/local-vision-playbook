---
id: pitfalls.safetensors-no-metadata
title: 权重 safetensors 缺 header metadata 时，transformers 会抛 NoneType.get
summary: from_pretrained 读 state_dict 时对 metadata 调 .get()，而该权重没有 metadata。
type: how-to
kind: pitfall
status: active
owner: "@wandou"
severity: high
silence: crash
scope: project:local-vision-playbook
symptom: 加载模型时立刻崩，栈顶是 metadata.get("format")，报 'NoneType' object has no attribute 'get'。
symptoms:
  - NoneType object has no attribute 'get'
  - 模型加载在第一秒就失败
cause: transformers 4.46 的 load_state_dict 假定 safetensors header 带 metadata；Unlimited-SVG 的权重保存时没写 metadata，shard.metadata() 返回 None。
detect: python -c "from safetensors import safe_open; f=safe_open('models/Unlimited-SVG/model-00001-of-000001.safetensors',framework='pt'); print(f.metadata())" —— 打印 None 即命中。
avoid: 加载前先探测 metadata，为空就改走显式 state_dict 注入，不要指望 transformers 兜底。
recover: 用 safe_open 判空 → load_file 读全量 → 以 state_dict 参数传入 from_pretrained，并关闭 low_cpu_mem_usage。
applies_to: [docs.usage]
source_type: doc
source: server/engine.py
last_reviewed: 2026-12-03
confidence: high
related: []
---

# 权重 safetensors 缺 header metadata 时，transformers 会抛 NoneType.get

## 症状

```
File ".../transformers/modeling_utils.py", line 557, in load_state_dict
    if metadata.get("format") not in ["pt", "tf", "flax", "mlx"]:
AttributeError: 'NoneType' object has no attribute 'get'
```

首次加载就崩，与显存、精度、设备都无关。

## 根因

transformers 4.46 在读 safetensors 时假定 header 带 `metadata` 字段，用它判断权重格式。
百度这个权重保存时没写 metadata，`shard.metadata()` 返回 `None`，于是 `.get()` 直接炸。
官方 README 的示例脚本里有这段兜底，容易被当成"可选优化"跳过。

## 判据

```python
from safetensors import safe_open
with safe_open(path, framework="pt", device="cpu") as f:
    print(f.metadata())      # None -> 命中
```

## 避免

`from_pretrained` 之前先探测，把两条路径写死：

```python
options = {"low_cpu_mem_usage": True}
if len(weights) == 1:
    with safe_open(weights[0], framework="pt", device="cpu") as shard:
        if shard.metadata() is None:
            options = {"low_cpu_mem_usage": False, "state_dict": load_file(weights[0])}
```

## 恢复

1. 关掉 `low_cpu_mem_usage`（它与显式 state_dict 互斥）。
2. 用 `load_file` 把 6.7 GB 读进内存再注入；64 GB 内存足够，峰值会高但只在加载期。
3. 重跑，确认不再抛错。

## 证据

- 代码：`server/engine.py::Engine._load`、`scripts/infer_local.py::build_model`。
- 实测：首次运行即命中，加兜底后加载 10.7–12.6 秒成功。
