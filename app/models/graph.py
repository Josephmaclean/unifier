import falkordb
from falkordb_orm import SchemaManager

from app.models.class_node import ClassNode
from app.models.column_node import ColumnNode
from app.models.entity_node import EntityNode
from app.models.function import FunctionNode
from app.models.library import LibraryNode
from app.models.module_node import ModuleNode
from app.models.resource import ResourceNode
from app.models.service import ServiceNode
from app.models.table_node import TableNode
from app.models.terraform_res import TerraformResNode
from app.models.vulnerability import VulnerabilityNode

_ENTITY_CLASSES = [
    ServiceNode,
    ModuleNode,
    FunctionNode,
    ClassNode,
    ResourceNode,
    EntityNode,
    LibraryNode,
    TableNode,
    ColumnNode,
    TerraformResNode,
    VulnerabilityNode,
]


def apply_schema(graph: falkordb.Graph) -> None:
    SchemaManager(graph).ensure_schema(_ENTITY_CLASSES)
