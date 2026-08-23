from app.module_registry import Module
from .api.v1.router import router

module = Module(
    name="printing",
    display_name="Printing",
    router=router,
    models=[]
)
