"""config_budget.py: exact counts, FLOP terms, KV cache, validator, and config ingestion."""
from __future__ import annotations

import json
import subprocess
import sys

import pytest
import torch

CONFIGS = "assets/hf-configs"


def test_every_preset_has_an_exact_published_total(budget):
    assert set(budget.PUBLISHED_TOTALS) == set(budget.PRESETS) - {"llama3.2-1b", "mistral-7b"}


@pytest.mark.parametrize("preset", [
    "gpt2-124m", "llama3-8b", "qwen2.5-0.5b", "smollm2-135m", "qwen3-8b", "olmo2-7b",
    "gemma3-1b", "mixtral-8x7b", "olmoe-1b-7b", "qwen3-30b-a3b", "gpt-oss-20b",
    "deepseek-v2-lite", "deepseek-v3"])
def test_parameter_count_matches_the_checkpoint_exactly(budget, preset):
    assert budget.param_breakdown(budget.PRESETS[preset])["total"] == budget.PUBLISHED_TOTALS[preset]


@pytest.mark.parametrize(("filename", "preset"), [
    ("qwen3-8b.json", "qwen3-8b"), ("olmo2-7b.json", "olmo2-7b"), ("gemma-3-1b.json", "gemma3-1b"),
    ("mixtral-8x7b.json", "mixtral-8x7b"), ("olmoe-1b-7b.json", "olmoe-1b-7b"),
    ("qwen3-30b-a3b.json", "qwen3-30b-a3b"), ("gpt-oss-20b.json", "gpt-oss-20b"),
    ("deepseek-v2-lite.json", "deepseek-v2-lite"), ("deepseek-v3.json", "deepseek-v3")])
def test_hf_config_ingestion_reproduces_the_checkpoint_total(budget, skill_root, filename, preset):
    c = budget.from_hf(str(skill_root / CONFIGS / filename))
    assert budget.param_breakdown(c)["total"] == budget.PUBLISHED_TOTALS[preset]


def test_olmo2_qk_norm_spans_the_full_projection_not_one_head(budget):
    c = budget.PRESETS["olmo2-7b"]
    assert budget.attention_params(c)["qk_norm"] == 2 * 4096


def test_qwen3_qk_norm_is_one_gain_vector_per_head_shape(budget):
    assert budget.attention_params(budget.PRESETS["qwen3-8b"])["qk_norm"] == 2 * 128


def test_active_parameters_drop_unused_experts_only(budget):
    c = budget.PRESETS["qwen3-30b-a3b"]
    p = budget.param_breakdown(c)
    expert = 3 * 2048 * 768
    assert p["total"] - p["active"] == 48 * (128 - 8) * expert


@pytest.mark.parametrize(("preset", "convention"), [
    ("qwen3-30b-a3b", "active"), ("gpt-oss-20b", "active_with_unembedding")])
def test_active_count_matches_the_lab_convention(budget, preset, convention):
    p = budget.param_breakdown(budget.PRESETS[preset])
    claim = budget.PUBLISHED_ACTIVE[preset]
    assert abs(p[convention] - claim) / claim < 0.02


def test_dense_model_active_equals_total(budget):
    p = budget.param_breakdown(budget.PRESETS["llama3-8b"])
    assert p["active"] == p["total"]


def test_moe_dense_flops_use_active_not_total_parameters(budget):
    c = budget.PRESETS["mixtral-8x7b"]
    p = budget.param_breakdown(c)
    assert budget.flops_per_token(c, p)["dense"] == 6 * p["active_non_embedding"]


def test_flops_include_the_output_projection(budget):
    c = budget.PRESETS["qwen2.5-0.5b"]
    flops = budget.flops_per_token(c, budget.param_breakdown(c))
    assert flops["head"] == 6 * c.vocab * c.d_model


def test_flop_total_is_the_sum_of_its_terms(budget):
    c = budget.PRESETS["llama3-8b"]
    f = budget.flops_per_token(c, budget.param_breakdown(c))
    assert f["total"] == f["dense"] + f["head"] + f["attention"]


def test_dense_attention_flops_equal_palm_formula(budget):
    c = budget.PRESETS["llama3-8b"]
    f = budget.flops_per_token(c, budget.param_breakdown(c))
    assert f["attention"] == 12 * c.n_layers * c.n_heads * c.head_dim * c.seq_len


def test_llama3_8b_kv_cache_is_128_kib_per_token(budget):
    assert budget.kv_cache_bytes_per_token(budget.PRESETS["llama3-8b"]) == 128 * 1024


def test_mla_caches_latent_plus_shared_rope_key(budget):
    c = budget.PRESETS["deepseek-v3"]
    assert budget.kv_elements_per_token_per_layer(c) == 512 + 64


def test_deepseek_v3_mla_cache_is_70272_bytes_per_token(budget):
    assert budget.kv_cache_bytes_per_token(budget.PRESETS["deepseek-v3"]) == 61 * 576 * 2


def test_sliding_layers_stop_growing_at_the_window(budget):
    c = budget.PRESETS["gpt-oss-20b"]
    per_layer = 2 * 8 * 64 * 2
    assert budget.kv_cache_bytes(c, 4096) == (12 * 4096 + 12 * 128) * per_layer


def test_sliding_layers_cost_the_same_below_the_window(budget):
    c = budget.PRESETS["gpt-oss-20b"]
    per_layer = 2 * 8 * 64 * 2
    assert budget.kv_cache_bytes(c, 100) == 24 * 100 * per_layer


@pytest.mark.parametrize("preset", [
    "llama3-8b", "llama3.2-1b", "qwen2.5-0.5b", "qwen3-8b",
    "mistral-7b", "olmo2-7b", "smollm2-135m"])
def test_validator_raises_no_warning_on_a_shipping_dense_model(budget, preset):
    c = budget.PRESETS[preset]
    severities = [s for s, _ in budget.validate(c, budget.param_breakdown(c), None)]
    assert "WARN" not in severities and "ERROR" not in severities


@pytest.mark.parametrize("preset", ["mixtral-8x7b", "qwen3-30b-a3b", "deepseek-v2-lite", "deepseek-v3"])
def test_validator_raises_no_error_on_a_shipping_moe_model(budget, preset):
    c = budget.PRESETS[preset]
    severities = [s for s, _ in budget.validate(c, budget.param_breakdown(c), None)]
    assert "ERROR" not in severities


def test_validator_warns_when_moe_is_barely_sparse(budget):
    c = budget.Config(d_model=1024, n_layers=8, n_heads=8, vocab=32000, d_ff=2816,
                      n_experts=4, top_k=3)
    msgs = [m for s, m in budget.validate(c, budget.param_breakdown(c), None) if s == "WARN"]
    assert any("barely sparse" in m for m in msgs)


def test_gpt2_only_warning_is_its_unpadded_vocab(budget):
    c = budget.PRESETS["gpt2-124m"]
    warns = [m for s, m in budget.validate(c, budget.param_breakdown(c), None) if s == "WARN"]
    assert len(warns) == 1 and warns[0].startswith("vocab=50257 is not a multiple of 64")


def test_validator_errors_on_uneven_gqa_groups(budget):
    c = budget.Config(d_model=512, n_layers=8, n_heads=8, n_kv_heads=3, vocab=32000, d_ff=1408)
    assert ("ERROR" in [s for s, _ in budget.validate(c, budget.param_breakdown(c), None)])


def test_top_k_above_expert_count_is_rejected(budget):
    with pytest.raises(ValueError, match="top_k=9 must be between 1 and n_experts=8"):
        budget.Config(d_model=512, n_layers=4, n_heads=8, vocab=32000, d_ff=1408, n_experts=8, top_k=9)


def test_gpt2_style_config_json_reproduces_published_count(budget, tmp_path):
    cfg = {"n_embd": 768, "n_layer": 12, "n_head": 12, "vocab_size": 50257,
           "n_positions": 1024, "n_inner": None}
    path = tmp_path / "config.json"
    path.write_text(json.dumps(cfg))
    assert budget.param_breakdown(budget.from_hf(str(path)))["total"] == 124_439_808


def test_llama_style_config_json_reproduces_published_count(budget, tmp_path):
    cfg = {"hidden_size": 4096, "num_hidden_layers": 32, "num_attention_heads": 32,
           "num_key_value_heads": 8, "vocab_size": 128256, "intermediate_size": 14336,
           "max_position_embeddings": 131072, "tie_word_embeddings": False,
           "hidden_act": "silu", "rms_norm_eps": 1e-5, "model_type": "llama"}
    path = tmp_path / "config.json"
    path.write_text(json.dumps(cfg))
    assert budget.param_breakdown(budget.from_hf(str(path)))["total"] == 8_030_261_248


def test_linear_attention_hybrid_is_refused(budget, tmp_path):
    path = tmp_path / "config.json"
    path.write_text(json.dumps({"hidden_size": 2048, "num_hidden_layers": 4,
                                "layer_types": ["linear_attention"] * 3 + ["full_attention"]}))
    with pytest.raises(ValueError, match="linear attention or state-space"):
        budget.from_hf(str(path))


def test_gated_shared_expert_is_refused(budget, tmp_path):
    path = tmp_path / "config.json"
    path.write_text(json.dumps({"hidden_size": 2048, "num_hidden_layers": 4, "num_experts": 60,
                                "shared_expert_intermediate_size": 5632}))
    with pytest.raises(ValueError, match="gated shared expert"):
        budget.from_hf(str(path))


def test_self_test_passes(budget, capsys):
    assert budget.self_test() == 0


# --- configs the script does not model must be refused, not miscounted ------------

LLAMA_KEYS = {"hidden_size": 2048, "num_hidden_layers": 4, "num_attention_heads": 16,
              "num_key_value_heads": 4, "vocab_size": 32000, "intermediate_size": 5632}


def write_config(tmp_path, **keys):
    path = tmp_path / "config.json"
    path.write_text(json.dumps(keys))
    return str(path)


@pytest.mark.parametrize("extra", [
    {"model_type": "ernie4_5_moe", "moe_num_experts": 64, "moe_k": 6},
    {"model_type": "nemotron_h", "hybrid_override_pattern": "M-M*"},
    {"model_type": "starcoder2", "hidden_act": "gelu_pytorch_tanh"},
    {"model_type": "gpt_neox"},
    {"model_type": "deepseek_v32", "index_topk": 2048},
    {},
])
def test_an_architecture_that_is_not_modeled_is_refused(budget, tmp_path, extra):
    with pytest.raises(ValueError, match="not modeled"):
        budget.from_hf(write_config(tmp_path, **LLAMA_KEYS, **extra))


def test_other_models_with_gpt2_key_names_are_refused(budget, tmp_path):
    path = write_config(tmp_path, model_type="gptj", n_embd=4096, n_layer=28, n_head=16, vocab_size=50400)
    with pytest.raises(ValueError, match="gptj"):
        budget.from_hf(path)


def test_a_refused_config_ends_without_a_traceback(skill_root, tmp_path):
    path = write_config(tmp_path, model_type="opt", hidden_size=2048, num_hidden_layers=24)
    proc = subprocess.run(check=False, args=[sys.executable, str(skill_root / "scripts" / "config_budget.py"),
                           "--from-hf-config", path], capture_output=True, text=True)
    assert proc.returncode == 2
    assert "not modeled" in proc.stderr and "Traceback" not in proc.stderr


@pytest.mark.parametrize(("preset", "hub_total"), [
    ("llama3.2-1b", 1_235_814_400), ("mistral-7b", 7_241_732_096)])
def test_the_two_presets_outside_the_self_test_are_exact_too(budget, preset, hub_total):
    assert budget.param_breakdown(budget.PRESETS[preset])["total"] == hub_total


def notes(budget, path):
    c = budget.from_hf(path)
    return " ".join(m for s, m in budget.validate(c, budget.param_breakdown(c), None) if s == "NOTE")


def test_parts_left_out_of_the_total_are_named(budget, skill_root, tmp_path):
    assert "multi-token-prediction" in notes(budget, str(skill_root / CONFIGS / "deepseek-v3.json"))
    text = {**LLAMA_KEYS, "model_type": "mistral"}
    wrapped = write_config(tmp_path, model_type="mistral3", text_config=text, vision_config={})
    assert "vision" in notes(budget, wrapped)
    plain = write_config(tmp_path, **text)
    assert "multi-token" not in notes(budget, plain) and "vision" not in notes(budget, plain)


def test_a_capped_context_length_is_named(budget, tmp_path):
    path = write_config(tmp_path, **LLAMA_KEYS, model_type="llama", max_position_embeddings=131072)
    assert budget.from_hf(path).seq_len == 32768
    assert "131,072" in notes(budget, path)


def test_rope_theta_is_read_from_the_nested_form(budget, tmp_path):
    path = write_config(tmp_path, **LLAMA_KEYS, model_type="llama",
                        rope_parameters={"rope_type": "default", "rope_theta": 500000.0})
    assert budget.from_hf(path).rope_theta == 500000.0


# --- activation memory ----------------------------------------------------------------

def saved_elements(module, x):
    """Distinct elements autograd keeps for the backward pass, parameters excluded."""
    own = {p.untyped_storage().data_ptr() for p in module.parameters()}
    kept = {}

    def pack(t):
        if t.untyped_storage().data_ptr() not in own:
            kept[t.untyped_storage().data_ptr()] = t.untyped_storage().nbytes() // t.element_size()
        return t

    with torch.autograd.graph.saved_tensors_hooks(pack, lambda t: t):
        module(x)
    return sum(kept.values())


def test_activation_estimate_counts_every_mlp_tensor_autograd_keeps(budget, block):
    cfg = block.Cfg()
    tokens = 8
    x = torch.randn(1, tokens, cfg.d_model)
    per_token = (saved_elements(block.SwiGLU(cfg), x) - x.numel()) / tokens
    assert per_token == 4 * cfg.d_ff
    narrow, wide = (budget.Config(d_model=64, n_layers=1, n_heads=4, vocab=128, d_ff=w, seq_len=1)
                    for w in (128, 192))
    added = budget.activation_memory(wide, 1, False) - budget.activation_memory(narrow, 1, False)
    assert added == 2 * 4 * (192 - 128)              # bf16: two bytes per element


def test_activation_estimate_is_close_to_a_measured_llama(budget):
    """43.0 MiB per layer for 1,024 tokens: saved tensors of transformers 5.27.1's Llama
    (bf16, sdpa, CPU, not compiled), measured 2026-12-16."""
    c = budget.Config(d_model=960, n_layers=1, n_heads=15, n_kv_heads=5, d_ff=2560,
                      vocab=49152, seq_len=1024, tie_embeddings=True)
    assert budget.activation_memory(c, 1, False) == pytest.approx(43.0 * 2**20, rel=0.15)


def test_logits_have_their_own_memory_row(budget):
    c = budget.Config(d_model=960, n_layers=32, n_heads=15, n_kv_heads=5, d_ff=2560,
                      vocab=49152, seq_len=2048, tie_embeddings=True)
    assert budget.logits_memory(c, 8) == 8 * 2048 * 49152 * 4
    assert "| logits and loss |" in budget.report(c, None, 8, False)


def run_cli(skill_root, *args):
    return subprocess.run([sys.executable, str(skill_root / "scripts" / "config_budget.py"), *args],
                          capture_output=True, text=True, check=False)


@pytest.mark.parametrize("source", [("--preset", "llama3-8b"), ("--from-hf-config", "CONFIG")])
@pytest.mark.parametrize(("flag", "value"), [("--n-layers", ("4",)), ("--tie", ()), ("--n-experts", ("8",))])
def test_a_shape_flag_next_to_a_complete_config_is_refused(skill_root, tmp_path, source, flag, value):
    config = tmp_path / "config.json"
    config.write_text(json.dumps({"model_type": "llama", "hidden_size": 64, "num_hidden_layers": 2, "num_attention_heads": 4,
                                  "vocab_size": 100, "intermediate_size": 128}))
    out = run_cli(skill_root, source[0], source[1].replace("CONFIG", str(config)), flag, *value)
    assert out.returncode == 2
    assert f"{flag} has no effect with {source[0]}" in out.stderr


def test_run_options_still_work_with_a_preset(skill_root):
    out = run_cli(skill_root, "--preset", "llama3-8b", "--seq-len", "4096", "--batch", "2", "--tokens", "1e9", "--json")
    assert out.returncode == 0
    assert json.loads(out.stdout)["config"]["seq_len"] == 4096


def test_an_impossible_shape_is_refused_without_a_traceback(skill_root):
    out = run_cli(skill_root, "--d-model", "100", "--n-layers", "2", "--n-heads", "3", "--vocab", "10", "--d-ff", "10")
    assert out.returncode == 2
    assert "Traceback" not in out.stderr
    assert "head" in out.stderr
