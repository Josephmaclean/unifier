from __future__ import annotations

from enum import StrEnum

from falkordb_orm import indexed, node


class ResourceType(StrEnum):
    POSTGRES = "postgres"
    S3 = "s3"
    SQS = "sqs"
    KAFKA = "kafka"
    REDIS = "redis"
    MYSQL = "mysql"
    MONGODB = "mongodb"
    DYNAMODB = "dynamodb"
    ELASTICSEARCH = "elasticsearch"


@node("Resource")
class ResourceNode:
    id: int | None = None
    name: str = indexed()
    type: str
    identifier: str = indexed()
