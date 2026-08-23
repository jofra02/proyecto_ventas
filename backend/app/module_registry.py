from fastapi import FastAPI
from dataclasses import dataclass
from typing import List, Optional


@dataclass
class Module:
    name: str
    display_name: Optional[str] = None  # User-facing name
    router: Optional[object] = None  # FastAPI APIRouter
    models: List[object] = None

    def __post_init__(self):
        if self.models is None:
            self.models = []
        if self.display_name is None:
            self.display_name = self.name.title()


class ModuleRegistry:
    def __init__(self):
        self.modules: List[Module] = []

    def register_module(self, module: Module):
        self.modules.append(module)
        print(f"Module registered: {module.name}")

    def include_routers(self, app: FastAPI, prefix: str = ""):
        for module in self.modules:
            if module.router:
                app.include_router(module.router, prefix=prefix)


registry = ModuleRegistry()
