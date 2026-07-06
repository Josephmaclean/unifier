from __future__ import annotations

from dataclasses import dataclass, field

import falkordb


@dataclass
class RepoInfo:
    type: str
    url: str
    state: str | None


@dataclass
class ResourceInfo:
    type: str
    identifier: str


@dataclass
class ProjectStats:
    library_count: int = 0
    direct_count: int = 0
    transitive_count: int = 0
    vuln_count: int = 0
    function_count: int = 0
    module_count: int = 0


@dataclass
class ProjectSummary:  # pylint: disable=too-many-instance-attributes
    name: str
    team: str
    tier: str
    health: str  # "unknown" | "healthy" | "degraded"
    healthcheck_url: str | None
    repo_count: int
    library_count: int
    vuln_count: int


@dataclass
class ProjectDetail:  # pylint: disable=too-many-instance-attributes
    name: str
    team: str
    tier: str
    language: str
    healthcheck_url: str | None
    repositories: list[RepoInfo] = field(default_factory=list)
    resources: list[ResourceInfo] = field(default_factory=list)
    stats: ProjectStats = field(default_factory=ProjectStats)
    last_ingested: str = ""


def list_projects(graph: falkordb.Graph) -> list[ProjectSummary]:
    result = graph.query(
        "MATCH (s:Service) RETURN s.name, s.team, s.tier, s.healthcheck ORDER BY s.name"
    )
    projects: list[ProjectSummary] = []
    for row in result.result_set:
        name = str(row[0] or "")
        stats = _get_stats(graph, name)
        projects.append(
            ProjectSummary(
                name=name,
                team=str(row[1] or ""),
                tier=str(row[2] or "standard"),
                health="unknown",
                healthcheck_url=str(row[3]) if row[3] else None,
                repo_count=1,
                library_count=stats.library_count,
                vuln_count=stats.vuln_count,
            )
        )
    return projects


def get_project(graph: falkordb.Graph, name: str) -> ProjectDetail | None:
    result = graph.query(
        "MATCH (s:Service {name: $name}) "
        "RETURN s.name, s.team, s.tier, s.language, s.healthcheck, s.url",
        {"name": name},
    )
    rows = result.result_set
    if not rows:
        return None

    row = rows[0]
    svc_name = str(row[0] or "")
    repos = _get_repos_from_url(str(row[5] or ""))
    resources = _get_resources(graph, svc_name)
    stats = _get_stats(graph, svc_name)

    return ProjectDetail(
        name=svc_name,
        team=str(row[1] or ""),
        tier=str(row[2] or "standard"),
        language=str(row[3] or ""),
        healthcheck_url=str(row[4]) if row[4] else None,
        repositories=repos,
        resources=resources,
        stats=stats,
    )


def _get_stats(graph: falkordb.Graph, service_name: str) -> ProjectStats:
    stats = ProjectStats()

    lib_result = graph.query(
        "MATCH (s:Service {name: $name})-[:DEPENDS_ON]->(l:Library) "
        "RETURN count(l), "
        "sum(CASE WHEN l.has_known_vulns = true THEN 1 ELSE 0 END)",
        {"name": service_name},
    )
    if lib_result.result_set:
        row = lib_result.result_set[0]
        stats.library_count = int(row[0] or 0)
        stats.vuln_count = int(row[1] or 0)

    func_result = graph.query(
        "MATCH (s:Service {name: $name})-[:HAS_FILE]->(m:Module)-[:DEFINES_FUNCTION]->(f:Function) "
        "RETURN count(DISTINCT f), count(DISTINCT m)",
        {"name": service_name},
    )
    if func_result.result_set:
        row = func_result.result_set[0]
        stats.function_count = int(row[0] or 0)
        stats.module_count = int(row[1] or 0)

    return stats


def _get_repos_from_url(url: str) -> list[RepoInfo]:
    if url:
        return [RepoInfo(type="backend", url=url, state=None)]
    return []


def _get_resources(graph: falkordb.Graph, service_name: str) -> list[ResourceInfo]:
    result = graph.query(
        "MATCH (s:Service {name: $name})-[:OWNS]->(r:Resource) "
        "RETURN r.type, r.identifier ORDER BY r.identifier",
        {"name": service_name},
    )
    return [
        ResourceInfo(type=str(row[0] or ""), identifier=str(row[1] or ""))
        for row in result.result_set
    ]
