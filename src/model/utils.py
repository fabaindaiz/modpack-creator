from typing import Any, ClassVar
from pydantic import BaseModel, GetJsonSchemaHandler
from pydantic.json_schema import JsonSchemaValue
from pydantic_core import CoreSchema
from src.library.datatypes import CustomEnum

ID_DESCRIPTION = "The document id, a 24-hex ObjectId."

class AnswersItsId:
    """A document that a `/v1` answer reads from the base (d-7985ee-dd4415): its `_id` is always set there, so the
    answer's schema describes it and lists it in `required`. Only the answer's (serialization) schema: a body sent to
    the API never carries it. Beanie declares `_id` optional, as a document has none until it is inserted; the field
    itself is left as Beanie defines it. A document an answer may give unsaved (a panel server not registered here)
    sets `id_always_set` to False and gets only its own description."""
    id_always_set: ClassVar[bool] = True
    id_description: ClassVar[str] = ID_DESCRIPTION

    @classmethod
    def __get_pydantic_json_schema__(cls, core_schema: CoreSchema, handler: GetJsonSchemaHandler) -> JsonSchemaValue:
        json_schema: JsonSchemaValue = super().__get_pydantic_json_schema__(core_schema, handler)  # type: ignore[misc]
        target: dict[str, Any] = handler.resolve_ref_schema(json_schema)
        identity = target.get("properties", {}).get("_id")
        if identity is not None:
            identity["description"] = cls.id_description
            if cls.id_always_set and handler.mode == "serialization":
                if "_id" not in target.get("required", []):
                    target["required"] = ["_id", *target.get("required", [])]
                # Required, so never null: Beanie's optional `id` publishes `anyOf [ObjectId, null]`.
                options = [o for o in identity.get("anyOf", []) if o.get("type") != "null"]
                if "anyOf" in identity and len(options) == 1:
                    del identity["anyOf"]
                    identity.update(options[0])
                identity.pop("default", None)
        return json_schema

class FileHash(BaseModel):
    sha512: str
    sha1: str

class MinecraftLoaders(CustomEnum):
    bukkit = "bukkit"
    bungeecord = "bungeecord"
    fabric = "fabric"
    folia = "folia"
    forge = "forge"
    neoforge = "neoforge"
    paper = "paper"
    purpur = "purpur"
    quilt = "quilt"
    spigot = "spigot"
    sponge = "sponge"
    velocity = "velocity"
    waterfall = "waterfall"
