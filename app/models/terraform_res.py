from __future__ import annotations

from falkordb_orm import indexed, node


@node("TerraformRes")
class TerraformResNode:
    id: int | None = None
    resource_type: str = indexed()
    resource_name: str = indexed()
    module_path: str | None = None
