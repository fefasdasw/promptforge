"""PromptForge: compile structured specs into reusable prompts."""

__version__ = "0.1.0"

from .compiler import compile_prompt
from .model import PromptSpec, SpecError, load_spec

__all__ = ["PromptSpec", "SpecError", "compile_prompt", "load_spec", "__version__"]
