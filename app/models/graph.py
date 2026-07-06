import falkordb
from falkordb_orm import SchemaManager

from app.models.class_node import ClassNode
from app.models.entity_node import EntityNode
from app.models.file_node import FileNode
from app.models.function import FunctionNode
from app.models.library import LibraryNode
from app.models.resource import ResourceNode
from app.models.service import ServiceNode

_ENTITY_CLASSES = [
    ServiceNode,
    FileNode,
    FunctionNode,
    ClassNode,
    ResourceNode,
    EntityNode,
    LibraryNode,
]


def apply_schema(graph: falkordb.Graph) -> None:
    SchemaManager(graph).ensure_schema(_ENTITY_CLASSES)
