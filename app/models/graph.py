import falkordb
from falkordb_orm import SchemaManager

from app.models.class_node import ClassNode
from app.models.function import FunctionNode
from app.models.library import LibraryNode
from app.models.resource import ResourceNode
from app.models.service import ServiceNode
from app.models.table import TableNode

_ENTITY_CLASSES = [
    ServiceNode,
    FunctionNode,
    ClassNode,
    ResourceNode,
    TableNode,
    LibraryNode,
]


def apply_schema(graph: falkordb.Graph) -> None:
    SchemaManager(graph).ensure_schema(_ENTITY_CLASSES)
