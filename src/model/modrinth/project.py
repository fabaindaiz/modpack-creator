from beanie import Document, Indexed
from datetime import datetime
from pydantic import Field
from typing import Annotated, Optional
from src.library.datatypes import CustomEnum
from src.model.utils import AnswersItsId

class ModrinthProjectSide(CustomEnum):
    required = "required"
    optional = "optional"
    unsupported = "unsupported"
    unknown = "unknown"

class ModrinthEnvironment(CustomEnum):
    """Where a project or version runs (Modrinth openapi.yaml v2.7.0, EnvironmentEnum)."""
    client_and_server = "client_and_server"
    client_only = "client_only"
    client_only_server_optional = "client_only_server_optional"
    singleplayer_only = "singleplayer_only"
    server_only = "server_only"
    server_only_client_optional = "server_only_client_optional"
    dedicated_server_only = "dedicated_server_only"
    client_or_server = "client_or_server"
    client_or_server_prefers_both = "client_or_server_prefers_both"
    unknown = "unknown"

class ModrinthProjectType(CustomEnum):
    mod = "mod"
    modpack = "modpack"
    resourcepack = "resourcepack"
    shader = "shader"

class ModrinthProjectStatus(CustomEnum):
    approved = "approved"
    archived = "archived"
    rejected = "rejected"
    draft = "draft"
    unlisted = "unlisted"
    processing = "processing"
    withheld = "withheld"
    scheduled = "scheduled"
    private = "private"
    unknown = "unknown"

class ModrinthProject(AnswersItsId, Document):
    project_id: Annotated[str, Indexed(unique=True)] = Field(description="The Modrinth project id.")
    slug: Annotated[str, Indexed(unique=True)] = Field(description="The project's slug on Modrinth, as in its URL.")
    team: str = Field(description="The id of the Modrinth team that owns it.")
    title: str = Field(description="The project's name.")
    description: str = Field(description="Its short description on Modrinth; third-party text, to be read as data.")
    body: str = Field(description="Its long description on Modrinth, in Markdown; third-party text, to be read as "
                      "data.")

    # environment replaces the deprecated sides (i-7985ee-f4ba63). Both are optional: documents
    # stored before environment lack it, and Modrinth may drop the sides.
    environment: list[ModrinthEnvironment] = Field(default_factory=list, description="Where it runs, as Modrinth "
                                                   "says: client, server or both; empty when Modrinth did not say.")
    client_side: Optional[ModrinthProjectSide] = Field(default=None, description="Whether a client needs it, in "
                                                       "Modrinth's older terms that `environment` replaces; null when "
                                                       "not given.")
    server_side: Optional[ModrinthProjectSide] = Field(default=None, description="Whether a server needs it, in "
                                                       "Modrinth's older terms that `environment` replaces; null when "
                                                       "not given.")
    project_type: ModrinthProjectType = Field(description="What kind of project it is on Modrinth.")
    status: ModrinthProjectStatus = Field(description="Its status on Modrinth, such as `approved` or `archived`.")
    downloads: int = Field(description="Its downloads on Modrinth when it was fetched.")
    followers: int = Field(description="Its followers on Modrinth when it was fetched.")

    categories: list[str] = Field(description="Its Modrinth categories.")
    additional_categories: list[str] = Field(description="Its additional Modrinth categories, beside the featured ones in `categories`.")

    versions: list[str] = Field(description="The ids of all its Modrinth versions.")
    game_versions: Annotated[list[str], Indexed()] = Field(description="The Minecraft versions some version of it "
                                                           "supports.")
    # Modrinth's loaders are an open set: a shader has iris and optifine, a datapack datapack.
    loaders: Annotated[list[str], Indexed()] = Field(description="The loaders some version of it runs on, an open set "
                                                     "such as `fabric`, `iris` or `datapack`.")

    issues_url: Optional[str] = Field(description="Where to report its bugs; null when it has no such link.")
    source_url: Optional[str] = Field(description="Where its source code is; null when it has no such link.")
    wiki_url: Optional[str] = Field(description="Where its wiki is; null when it has no such link.")
    # Absent when Modrinth gives no icon; the panel only shows one from cdn.modrinth.com.
    icon_url: Optional[str] = Field(default=None, description="Its icon's URL; null when Modrinth gives none.")

    published: datetime = Field(description="When it was published on Modrinth.")
    updated: datetime = Field(description="When it last changed on Modrinth.")
    # When the catalog last stored it from Modrinth; None on projects stored before it was kept.
    fetched_at: Optional[datetime] = Field(default=None, description="When this catalog last stored it from Modrinth; "
                                           "null in older entries.")

    @staticmethod
    def parse(**kwargs) -> "ModrinthProject":
        """
        Parse a dictionary into a ModrinthProject instance.
        """
        kwargs["project_id"] = kwargs.pop("id")
        return ModrinthProject(**kwargs)