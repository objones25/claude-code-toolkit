from datasets import load_dataset
from peft import LoraConfig
from trl import SFTConfig, SFTTrainer

MODEL = "trl-internal-testing/tiny-Qwen3ForCausalLM"


def build_trainer(output_dir):
    data = load_dataset("json", data_files="data/chat.jsonl", split="train")
    args = SFTConfig(output_dir=output_dir, assistant_only_loss=True, max_length=4096, report_to=[],
                     per_device_train_batch_size=2, num_train_epochs=1, learning_rate=2e-4)
    return SFTTrainer(model=MODEL, args=args, train_dataset=data,
                      peft_config=LoraConfig(r=8, lora_alpha=16, target_modules="all-linear"))
