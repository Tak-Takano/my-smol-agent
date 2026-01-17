import yaml
from pydantic import BaseModel, Field, field_validator
from typing import Any
from pathlib import Path
from prompt_toolkit.styles import Style

SUPPORTED_MODELS = ['gpt-5', 'gpt-5-mini', 'gpt-5-nano']
DEFAULT_MODEL = 'gpt-5-mini'
VALID_MODES = ["one", "command", "chat", "edit", "send", "end"]
TASK_IDS = ["SIMPLE_TRANS", "DOC_TRANS", "DOC_REPORT", "CODE_EDIT", "WEB_REPORT"]

class Colors(BaseModel):
    reset:str = "\x1b[0m"
    lightred:str = "\x1b[91m"
    yellow:str = "\x1b[93m"
    lightblue:str = "\x1b[94m"
    lightcyan:str = "\x1b[96m"

colors = Colors()

custom_style = Style.from_dict({
    "qmark": "fg:ansibrightcyan",
    "question": "fg:ansibrightcyan",
    "answer": "fg:ansibrightcyan",
    "pointer": "fg:ansibrightcyan",
})


class AppConfig(BaseModel):
    # keys
    mode: str = "command"
    model:str = "gpt-5-nano"
    directory:Path = Field(default_factory=lambda: Path(".").resolve())
    prompt:str = ""
    task_id:str = "SIMPLE_TRANS"

    def save_to_yaml(self, file_path: str):
            exclude_keys = {"directory", "prompt"}
            data = self.model_dump(exclude=exclude_keys, mode='json')

            with open(file_path, "w", encoding="utf-8") as f:
                yaml.dump(data, f, default_flow_style=False, allow_unicode=True)
            print(f"Settings saved to {file_path}")

    @field_validator("model")
    @classmethod
    def validate_model_name(cls, v:str) -> str:
        if v not in SUPPORTED_MODELS:
            raise ValueError(f"Invalid model name {v}")
        return v

    @field_validator("mode")
    @classmethod
    def validate_mode(cls, v:str) -> str:
        if v not in VALID_MODES:
            raise ValueError(f"Invalid mode {v}")
        return v

    @classmethod
    def load_from_yaml(cls, file_path: str) -> "AppConfig":
        path = Path(file_path)
        if not path.exists():
            print(f"{file_path} not found, using defaults.")
            return cls()

        with open(file_path, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f) or {}
            return cls.model_validate(data)

    def update_from_dict(self, data: dict[str, Any]):
        new_data = self.model_dump()
        new_data.update(data)

        updated_obj = self.model_validate(new_data)
        for key, value in updated_obj.model_dump().items():
            setattr(self, key, value)

    def show(self):
        new_data = self.model_dump()
        return ", ".join([f"{key}:{value}" for key, value in new_data.items() if key not in ["prompt"]])

config = AppConfig()