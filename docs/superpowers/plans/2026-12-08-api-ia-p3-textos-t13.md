# Textos aprobados de T13

**Aprobados sin cambios por el dueño el 2026-12-08 (d-7985ee-5ceab4).**

Plan `docs/superpowers/plans/2026-12-08-api-ia-p3.md`, tarea T13 y `_id` (d-7985ee-dd4415). Cada descripción
nueva o cambiada de una propiedad de los esquemas de respuesta de `/v1`, en inglés, por esquema. Entran «sin ver»
(d-7985ee-47cbd1): el dueño las aprueba o cambia en la página de textos al final de la corrida.

367 nuevas y 13 cambiadas.

## ActorRef

- `iss`: The identity provider that signed the person in (OIDC `iss`); with `sub`, who it is.
- `sub`: The person's id at that provider (OIDC `sub`); with `iss`, who it is.
- `name`: The person's name then, for display only.
- `key_id`: The id of the API key it was done with; null when it was done in a session.
- `key_name`: That API key's name; null when it was done in a session.

## Alternative

- `version_id`: The Modrinth version id.
- `version_number`: Its version number, for people to read.
- `channel`: Its channel, one the modpack does not take, such as `beta`.
- `published`: When Modrinth published it.

## ApproveResult

- `bundle`: The modpack after the approval.
- `approved`: Whether this call approved it; false when it already was.
- `in_force`: The number of the build in force after it: the recommended one, else the latest; null when there is none.
- `newer`: The numbers of the builds made after it.
- `recommended`: Whether it is the recommended build after the call.
- `created_at`: When the approved build was made.

## AuditEvent

- `_id`: The document id, a 24-hex ObjectId. (reemplaza: MongoDB document ObjectID)
- `at`: When it was done.
- `actor`: Who did it.
- `target`: What it was done to.
- `details`: What changed, as the action records it; its keys depend on `action`.
- `request_id`: The id of the HTTP request that did it, to match it with the server's logs; null when it came from a job or the scheduler.

## AuditPage

- `events`: The events of this page, newest first.
- `actors`: The people who did something in the log, each with its number of events.
- `actions`: The actions in the log, each with its number of events.
- `targets`: The targets in the log, each with its number of events; empty in one modpack's log, where the target is always the modpack.

## AuditTarget

- `kind`: What kind of thing it was done to: `bundle` (a modpack), `server`, `knowledge`, `replacement`, `api_key` or `diagnostics`.
- `id`: Its id: the document's `_id`, or the Modrinth project id of a `replacement`.
- `name`: Its name when the action was done; null when it was not known.

## AvailableUpdate

- `project_id`: The mod's Modrinth project id.
- `from_version`: The version number the build has.
- `to_version`: The newer version number Modrinth has.
- `pinned`: Whether the mod is pinned: shown for information, never counted nor announced.
- `title`: The mod's name; its project id when the catalog does not have it.
- `from_version_id`: The Modrinth version id the build has; empty in older checks.
- `to_version_id`: The newer Modrinth version id, to read its changelog; empty in older checks.
- `kind`: Why the channel matters: empty for a plain update; `beta` or `alpha` for one in the mod's channel exception; `leaves_beta` for a release that ends it.

## CandidateFile

- `filename`: The jar's file name.
- `url`: Where Modrinth serves it.
- `sha1`: The SHA-1 of its bytes, in hex.
- `sha512`: The SHA-512 of its bytes, in hex.
- `size`: Its size, in bytes.

## ClaimedFile

- `sha512`: The SHA-512 of the jar's bytes, in hex.
- `project_id`: The Modrinth project id it was confirmed as.

## Comparison

- `matching`: The files at the version the build has.
- `different_version`: The files of a mod of the build at another version, each with what the build has.
- `missing`: What the build puts on the server that the server lacks.
- `extra`: The files Modrinth knows that the build does not put on the server, or a second file of one mod.
- `unknown`: The files Modrinth does not know, or too large to read: reported, never guessed or deleted.
- `local`: The files the build explains as its local files.
- `client_only`: The Modrinth project ids of extra files that the build has but keeps off the server.

## ExpectedEntry

- `project_id`: The Modrinth project id.
- `version_id`: The Modrinth version id the build has.
- `server`: Whether it goes on the server: `include`, `exclude`, or `admin` while it waits for a decision.
- `version_number`: That version's number, for people to read; null when not known.

## Facet

- `value`: What is counted: a person's `sub`, an action, or a target as `kind:id`.
- `label`: What the value reads as for people: a name, or the value itself when there is none.
- `count`: How many events have it.

## IssueSide

- `project_id`: The mod's Modrinth project id.
- `title`: The mod's name when the issue was marked or last edited. (revisión)
- `broken_from`: The first version that breaks, included; null when every version before `fixed_in` breaks, or it is not known.
- `fixed_in`: The first version that works again, left out of the range; null when no fix is known.

## IssueVersion

- `version_id`: The Modrinth version id.
- `version_number`: The version number, for people to read.
- `published`: When Modrinth published it.
- `game_versions`: The Minecraft versions Modrinth lists it for.
- `loaders`: The loaders Modrinth lists it for.

## Job

- `_id`: The document id, a 24-hex ObjectId. (reemplaza: MongoDB document ObjectID)
- `key`: What the job works on, such as `server:<id>` or `bundle:<id>`: one active job per key at a time; null when it has no such limit.
- `payload`: The job's input, as it was queued; its keys depend on `kind`.
- `active`: Whether the job is still `queued` or `running`.
- `attempts`: How many times a worker has started it.
- `max_attempts`: How many attempts it gets before it ends as `failed`.
- `owner`: The worker that holds it while it runs, and the last one once it ended; null while it waits to start,
  its first time or a retry. (revisión)
- `lease_until`: Until when its worker holds it without a heartbeat; after that, another worker may take it over.
- `step`: The last step it finished; null before the first.
- `checkpoint`: What each finished step recorded, by step name: a retry starts after them.
- `error`: Why the last attempt failed; null while none has, and again once a later attempt succeeds. (revisión)
- `created_at`: When it was queued.
- `available_at`: Not started again before this time, after a failed attempt; null when it may start now.
- `finished_at`: When it ended as `done` or `failed`; null until then.
- `progress`: How far the running step is; null when it has not said.
- `waiting_until`: Until when it waits for an external API's rate limit; null when it is not waiting.
- `updated_at`: The last time its worker reported on it: a heartbeat, its progress or a wait.
- `requested_by`: Who asked for it; null for the jobs this API queues on its own.

## JobProgress

- `label`: What the job is processing now, for people to read.
- `done`: How many items of this step are done.
- `total`: How many items this step has in all.

## KnownIssue

- `_id`: The document id, a 24-hex ObjectId. (reemplaza: MongoDB document ObjectID)
- `a`: The first mod, and the versions of it that break.
- `b`: The other mod of the pair, and its versions that break; null when a version of `a` breaks on its own.
- `game_version`: The Minecraft version it happens on; null for any.
- `also_game_versions`: Other Minecraft versions it happens on too; ignored while `game_version` is null.
- `loader`: The loader it happens on; null for any.
- `status`: `suspected` when an editor marked it, then `confirmed` or `rejected` (a false alarm) by an operator.
- `summary`: What goes wrong, in a person's words.
- `note_ids`: The `_id`s of the version notes behind it, of the modpacks the caller reaches.
- `seen_in`: The `_id`s of the modpacks it was seen in, of those the caller reaches.
- `author`: Who marked it.
- `at`: When it was marked.
- `updated_at`: When it last changed.
- `rev`: Its revision, raised by each write: an edit sends the one it read, and is refused with 409 if another write came first.
- `key`: The key the mark was sent with: sending the same key again answers this entry instead of making a second one.

## LocalFile

- `filename`: The jar's file name.
- `sha512`: The SHA-512 of its bytes, in hex: what it is known by.
- `sha1`: The SHA-1 of its bytes, in hex.
- `size`: Its size, in bytes.

## Lock

- `entries`: Every mod chosen, with its version and file, dependencies included.
- `problems`: What could not be resolved. Empty is not enough to build: mods waiting for a server decision
  (`server` `admin`) and an incomplete catalog block a build too (409 `build_blocked`). (revisión)
- `suggestions`: Mods worth adding that nothing requires: optional dependencies and shader loaders.
- `needs_projects`: Modrinth project ids whose versions the catalog still lacks; empty when the resolution is complete.
- `needs_types`: Modrinth project ids whose type the catalog still lacks; empty when the resolution is complete.
- `needs_versions`: Modrinth version ids the catalog still lacks; empty when the resolution is complete.
- `excepted`: The Modrinth project ids resolved to a version outside the modpack's channels through their channel exception.
- `needs_bridged`: Modrinth project ids whose versions for the bridges' loaders the catalog still lacks; empty when the resolution is complete.
- `native_available`: Mods running through a bridge whose native version caught up, offered and never taken: Modrinth project id to version id.
- `native_behind`: Mods running through a bridge whose native version is still older than the installed one: Modrinth project id to version id.
- `free`: For pinned mods, the version resolving freely would take: Modrinth project id to version id.
- `free_needs`: Pinned mods whose free choice still needs versions the catalog lacks; they never block the resolution.

## LockEntry

- `project_id`: The Modrinth project id.
- `origin`: How it was asked for, `pack` or `admin`; null when it came in as a dependency.
- `project_type`: What it is, which decides where its file goes: `mod`, `shader`, `resourcepack` or `datapack`.
- `version_id`: The Modrinth version id chosen.
- `version_number`: That version's number, for people to read.
- `file`: The file to install; null when the version has none usable.
- `environment`: Where the version runs, as Modrinth says, such as `client_and_server` or `client_only`; null when Modrinth does not say.
- `server`: Whether it goes on the server: `include`, `exclude`, or `admin` while it waits for a person to decide.
- `reason`: Why it is in the modpack, in Spanish for people to read, such as «pedido por el admin».
- `requested_by`: The Modrinth project ids that depend on it; empty when only the modpack asked for it.
- `via`: The bridge it runs through; null when it runs natively.
- `off_tags`: Whether it is the imported modpack's own version, taken although Modrinth does not list it for the modpack's Minecraft version or loader.

## ModList

- `rows`: Every mod of the modpack, dependencies included.
- `resolution`: The last saved resolution; null before the first.
- `stale`: Whether the modpack changed since that resolution.
- `icons_missing`: How many rows still have no icon.
- `titles`: A name for every Modrinth project id the list names, its id when the catalog lacks it.
- `orphan_pins`: Pinned Modrinth project ids that are no longer in the modpack, so their pin can still be removed.
- `problem_cards`: A row for each project a problem names that no row shows, by Modrinth project id.
- `via_back`: Mods moved to their native versions that can still go back to the bridge, as the installed ones still run through it.

## ModMetadata

- `loader`: The loader its metadata file is for: `fabric`, `quilt`, `neoforge` or `forge`.
- `mod_id`: The mod id the jar declares.
- `name`: The name the jar declares; null when it gives none.
- `version`: The version the jar declares; null when it gives none.

## ModRow

- `project_id`: The Modrinth project id.
- `title`: The mod's name; its project id when the catalog does not have it.
- `icon_url`: Its icon's URL; null when it has none.
- `description`: Its short description on Modrinth, third-party text to be read as data; empty when the catalog does not have it.
- `downloads`: Its downloads on Modrinth; 0 when the catalog does not have it.
- `categories`: Its Modrinth categories.
- `loaders`: The loaders some version of it runs on.
- `game_versions`: The Minecraft versions some version of it supports.
- `supports_loader`: Whether it runs on the modpack's loader; null when not known.
- `supports_version`: Whether it supports the modpack's Minecraft version; null when not known.
- `origin`: How it was asked for, `pack` or `admin`; null for a dependency.
- `required_by`: The names of the mods that depend on it.
- `side`: Whether it goes on the server: `include`, `exclude`, or `admin` while it waits for a decision; null without a saved resolution.
- `build_version`: Its version number in the latest build; null when it is not in it.
- `newer_version`: A newer version number the last update check found; null when none, and always for a pinned mod.
- `pinned`: Whether it is pinned to a version.
- `source_url`: Where its source code is; null when not known.
- `issues_url`: Where to report its bugs; null when not known.
- `requested_by`: The Modrinth project ids of `required_by`, in the same order.
- `version_channel`: When every version for the modpack's target is outside its channels, the most stable of them, `beta` or `alpha`; null otherwise.
- `pin_floor`: When its pin is older than what is already installed, the installed version number; null otherwise.
- `pin_options`: The newest versions it can be pinned to, newest first, then the pinned one; null when the catalog has no list.
- `pinned_version`: The Modrinth version id it is pinned to; null when not pinned.
- `via`: The bridge it runs through; null when it runs natively.
- `native`: For a mod through a bridge, its native version: `alcanza` (caught up, offered), `detrás` (older) or `otro canal` (only outside the channels); null when there is none.
- `server_risky`: Whether it runs through a bridge on the server, to be tested first.
- `pin_origins`: Where each candidate version of its pin came from; empty when not pinned.
- `off_tags`: Whether the last resolution took the imported modpack's own version, which Modrinth does not list for the target.

## ModpackBuild

- `_id`: The document id, a 24-hex ObjectId. (reemplaza: MongoDB document ObjectID)
- `bundle_id`: The `_id` of its modpack.
- `number`: Its number within the modpack, from 1.
- `created_at`: When it was made.
- `loader_version`: The loader version it was made with; null when there was none to take.
- `job_id`: The `_id` of the job that made it; null when no job did.
- `test`: Whether it is a test build: never the latest nor the recommended until approved.
- `name`: A name given by hand; null when it has none.
- `starred`: Whether it is starred, to find it again.
- `stable`: Whether it was marked stable: it worked; several builds may be.
- `local_files`: The modpack's local files when it was made.
- `request`: What was resolved: the modpack's target, mods and rules then.
- `lock`: What the resolution chose: the exact version and file of every mod.

## ModpackBundle

- `_id`: The document id, a 24-hex ObjectId. (reemplaza: MongoDB document ObjectID)
- `name`: The modpack's name.
- `description`: The modpack's description, for people to read.
- `version`: The Minecraft version it is for, such as `1.20.1`.
- `loader`: The mod loader it runs on.
- `loader_version`: The loader version, fixed by hand; null to take the loader's stable one when a build is made (Forge and NeoForge need it set).
- `projects`: The Modrinth projects asked for; their dependencies are not listed, the resolution adds them.
- `local_files`: Jars that are not on Modrinth: kept on the servers by an update, never put in an `.mrpack`.
- `claimed_files`: Jars on servers that Modrinth does not know by hash, confirmed by hand as one of its projects.
- `channels`: The version channels it takes (`release`, `beta`, `alpha`), most stable first.
- `pins`: The pinned mods: Modrinth project id to the version id it is fixed to.
- `pin_origins`: Where each pin's candidate versions came from and which one is in use, by Modrinth project id.
- `pin_history`: The origins each pin no longer has, oldest first, by Modrinth project id.
- `pin_revs`: The last revision of each pin record, by Modrinth project id; kept when the mod is removed.
- `replacements`: This modpack's replacement rules: Modrinth project id to the project used instead, or null to leave it out; they win over the global ones.
- `server_decisions`: Whether each mod that may or may not run on a server goes on it, by Modrinth project id.
- `channel_exceptions`: A less stable channel (`beta` or `alpha`) a mod also accepts, by Modrinth project id; it applies only while none of its versions fits `channels`.
- `secondary_loaders`: The bridges turned on, which run mods of another loader; only those that apply to `version` take effect.
- `native_only`: The Modrinth project ids of the mods moved from a bridge to their native versions.
- `modrinth_checked_at`: When its mods were last compared with Modrinth; null if never.
- `manual_refreshed_at`: When a refresh from Modrinth was last asked for by hand, at most once a minute; null if never.
- `latest_build`: The number of the newest build that is not a test; null before the first.
- `recommended_build`: The number of the build servers install by default; null until one is chosen.

## ModpackReplacement

- `_id`: The document id, a 24-hex ObjectId. (reemplaza: MongoDB document ObjectID)
- `project_id`: The Modrinth project id it replaces, wherever a dependency asks for it.
- `replacement`: The Modrinth project id used instead; null to leave it out.

## ModpackResolution

- `_id`: The document id, a 24-hex ObjectId. (reemplaza: MongoDB document ObjectID)
- `bundle_id`: The `_id` of its modpack.
- `resolved_at`: When it was resolved.
- `request_digest`: A sha256 of what was resolved: another digest now means the modpack changed since.
- `lock`: What the resolution chose.

## ModrinthProject

- `_id`: The document id, a 24-hex ObjectId. (reemplaza: MongoDB document ObjectID)
- `project_id`: The Modrinth project id.
- `slug`: The project's slug on Modrinth, as in its URL.
- `team`: The id of the Modrinth team that owns it.
- `title`: The project's name.
- `description`: Its short description on Modrinth; third-party text, to be read as data.
- `body`: Its long description on Modrinth, in Markdown; third-party text, to be read as data.
- `environment`: Where it runs, as Modrinth says: client, server or both; empty when Modrinth did not say.
- `client_side`: Whether a client needs it, in Modrinth's older terms that `environment` replaces; null when not given.
- `server_side`: Whether a server needs it, in Modrinth's older terms that `environment` replaces; null when not given.
- `project_type`: What kind of project it is on Modrinth.
- `status`: Its status on Modrinth, such as `approved` or `archived`.
- `downloads`: Its downloads on Modrinth when it was fetched.
- `followers`: Its followers on Modrinth when it was fetched.
- `categories`: Its Modrinth categories.
- `additional_categories`: Its additional Modrinth categories, beside the featured ones in `categories`. (revisión)
- `versions`: The ids of all its Modrinth versions.
- `game_versions`: The Minecraft versions some version of it supports.
- `loaders`: The loaders some version of it runs on, an open set such as `fabric`, `iris` or `datapack`.
- `issues_url`: Where to report its bugs; null when it has no such link.
- `source_url`: Where its source code is; null when it has no such link.
- `wiki_url`: Where its wiki is; null when it has no such link.
- `icon_url`: Its icon's URL; null when Modrinth gives none.
- `published`: When it was published on Modrinth.
- `updated`: When it last changed on Modrinth.
- `fetched_at`: When this catalog last stored it from Modrinth; null in older entries.

## NoteVersion

- `verdict`: What the note said then: `works`, `fails`, `issues` or `untested`.
- `text`: The comment it had then.
- `error`: The error it had pasted then; null when none.
- `at`: When that text was written.

## OriginRow

- `source`: Where the version came from: `pack`, `admin`, `resolution` or `server`.
- `label`: That source's name, in Spanish for people to read.
- `version_id`: The Modrinth version id.
- `version_number`: Its version number; null when not known.
- `valid`: Whether it fits the modpack's Minecraft version, loader and channels; null when not checked.
- `problem`: Why it does not fit, in Spanish for people to read; null when it fits.
- `named_by`: What named it: the imported modpack and its version, or a server; null when nothing did.
- `in_use`: Whether it is the version the modpack uses.
- `server_id`: The `_id` of the server it came from; null for the other sources.

## PackProject

- `project_id`: The Modrinth project id.
- `origin`: How it entered the modpack: `pack` (with an imported modpack) or `admin` (added by hand).

## PastOrigin

- `origin`: The origin as it was.
- `until`: When it was replaced or dropped.
- `removed_mod`: Whether it went because the mod left the modpack.

## PinOrigin

- `source`: Where the version came from: `pack` (the imported modpack's own), `admin` (chosen by hand), `resolution` (what resolving freely takes) or `server` (what a scanned server runs).
- `version_id`: The Modrinth version id.
- `version_number`: Its version number, for people to read; null when not known.
- `valid`: Whether it fits the modpack's Minecraft version, loader and channels; null when it was not checked.
- `problem`: Why it does not fit, in the panel's words (Spanish); null when it fits or was not checked.
- `label`: What named it, for people to read: the imported modpack and its version, or a server.
- `at`: When it was recorded; null in older records.
- `server_id`: The `_id` of the server whose scan offered it; null for the other sources.

## PinRecord

- `origins`: Every candidate version of the mod, one per source (one per server for `server`).
- `selected`: The source in use; `resolution` or null when nothing is pinned and resolving chooses freely.
- `selected_key`: Which origin of that source is in use, as `server:<id>` when a source has several; null for the first one.
- `rev`: Its revision, raised by each write: a change made from an older one is refused with 409.

## Problem

- `kind`: What went wrong, as a stable code for programs.
- `project_id`: The Modrinth project id it is about; null when the project is not known.
- `detail`: What went wrong, in Spanish for people to read.
- `requested_by`: The Modrinth project ids that asked for it; empty when the modpack itself did.
- `alternative`: A version that would fit except for its channel, to accept as an exception; null when there is none.
- `conflict_with`: For `incompatible`, the Modrinth project id that declares it incompatible; null otherwise.
- `bridge`: The bridge, turned off in the modpack, that the mod is installed through; null otherwise.
- `pinned`: About a fixed version: true when a pin is at fault, false when a dependency asks for an exact version; null otherwise.

## PterodactylFile

- `name`: The file's name.
- `size`: Its size, in bytes.
- `mode_bits`: Its Unix permission bits, in octal, such as `644`.
- `is_file`: Whether it is a file; false for a directory.
- `is_symlink`: Whether it is a symbolic link.
- `mimetype`: Its media type, as the panel guesses it.
- `created_at`: When it was created, as the panel says.
- `modified_at`: When it was last modified.

## PterodactylServer

- `_id`: The document id, a 24-hex ObjectId; null for a panel server not registered here. (reemplaza: MongoDB document ObjectID)
- `identifier`: The server's short id in the Pterodactyl panel, as in its URL.
- `internal_id`: The server's numeric id in the Pterodactyl panel.
- `uuid`: The server's UUID in the Pterodactyl panel.
- `name`: The server's name in the panel.
- `node`: The panel node it runs on.
- `description`: The server's description in the panel.
- `status`: What the panel is doing with it, such as `installing` or `restoring_backup`; null when nothing.
- `is_suspended`: Whether the panel has it suspended.
- `is_installing`: Whether the panel is installing it.
- `is_transferring`: Whether the panel is moving it to another node.
- `bundle_id`: The `_id` of the modpack it runs, which its scans are compared with; null when it is not linked to one.

## ResolveRequest

- `target`: What it was resolved for: Minecraft version, loader, channels and bridges.
- `projects`: The Modrinth project ids asked for.
- `origins`: How each project entered the modpack, `pack` or `admin`, by Modrinth project id.
- `pins`: The pinned versions: Modrinth project id to version id.
- `replacements`: The replacement rules applied: Modrinth project id to the project used instead, or null to leave it out.
- `server_decisions`: Whether each mod that may or may not run on a server goes on it, by Modrinth project id.
- `channel_exceptions`: A less stable channel (`beta` or `alpha`) a mod also accepts while none of its versions fits the channels, by Modrinth project id.
- `floors`: The version ids each mod already has in the build in force and on linked servers, by Modrinth project id: a mod is never resolved to an older one unless pinned.
- `native_only`: The Modrinth project ids moved from a bridge to their native versions.
- `unchecked`: The pinned projects whose version is the imported modpack's own: taken even when Modrinth does not list it for the target.
- `free`: The pinned projects whose free choice the lock also reports, in `Lock.free`.

## SavedResolution

- `resolution`: The last resolution saved for the modpack.
- `stale`: Whether the modpack changed since: resolving again may give another result.

## ScanFile

- `path`: The file's path on the server.
- `size`: Its size, in bytes.
- `modified_at`: When it was last modified, as the panel says.
- `created_at`: When its metadata last changed on the server, for information only; null in older scans.
- `status`: `identified` when Modrinth knows it by hash, `unknown` when it does not, `too_large` when it was too large to read.
- `sha1`: The SHA-1 of its bytes, in hex; null when it was not read.
- `sha512`: The SHA-512 of its bytes, in hex; null when it was not read.
- `project_id`: The Modrinth project id it is; null when not identified.
- `version_id`: The Modrinth version id it is; null when not identified.
- `metadata`: What the jar says it is in its own metadata; null when it was not read or says nothing readable.
- `metadata_read`: Whether its metadata was looked for.
- `confirmed`: Whether its hashes come from its bytes; false when taken from the build after an update, until the next scan reads it.

## ServerScan

- `_id`: The document id, a 24-hex ObjectId. (reemplaza: MongoDB document ObjectID)
- `server_id`: The `_id` of the server scanned.
- `directory`: The server directory read, such as `/mods`.
- `scanned_at`: When it was read.
- `full`: Whether it hashed every jar again; false when it reused the hashes of files that did not change.
- `files`: Every file in the directory, with what it was identified as.
- `bundle_id`: The `_id` of the modpack the server was linked to then; null when it had none.
- `drift`: How the files compared with the modpack's build, as the message announced it (Spanish text for people); null when it was not compared.
- `full_reason`: Why it read every jar, such as `first`, `forced`, `periodic` or `restored`; null when it read only what changed.
- `node`: The panel node the server was on; null when the panel did not say.

## Suggestion

- `project_id`: The Modrinth project id suggested.
- `requested_by`: The Modrinth project ids that suggest it: an optional dependency, or a shader that needs its loader.

## Target

- `game_version`: The Minecraft version resolved for.
- `loader`: The mod loader resolved for.
- `channels`: The version channels taken: `release`, `beta`, `alpha`.
- `bridges`: The bridges turned on, which let mods of another loader run.

## UpdateCheck

- `_id`: The document id, a 24-hex ObjectId. (reemplaza: MongoDB document ObjectID)
- `bundle_id`: The `_id` of the modpack checked.
- `build_number`: The build checked: the modpack's recommended one then, else its latest; 0 when a failed check
  found neither, or could not read the modpack. (revisión)
- `checked_at`: When Modrinth was asked.
- `updates`: The newer versions Modrinth has for the build's mods.
- `error`: Why the check failed, as `Type: message`: Modrinth not answering, no build to check, or another error;
  null when it did not fail. (revisión)
- `notified_digest`: A digest of the updates this check announced, so the same ones are not announced twice; null when it announced nothing.

## UsersInternal

- `_id`: The document id, a 24-hex ObjectId. (reemplaza: MongoDB document ObjectID)
- `email`: The user's email, as the identity provider gave it.
- `name`: The user's name, as the identity provider gave it.
- `provider`: The identity provider the user signs in with, and who the user is there.
- `groups`: The user's groups at the identity provider, as of the last login.
- `last_login_at`: When the user last signed in; null if never since this was recorded.

## UsersProviderAuthentik

- `type`: The kind of identity provider; always `authentik`.
- `iss`: The identity provider that signed the person in (OIDC `iss`).
- `sub`: The person's id at that provider (OIDC `sub`); with `iss`, who it is.
- `name`: The name the provider gave at the last login.
- `email`: The email the provider gave at the last login.
- `email_verified`: Whether the provider says it verified that email.

## VersionNote

- `_id`: The document id, a 24-hex ObjectId. (reemplaza: MongoDB document ObjectID)
- `bundle_id`: The `_id` of the modpack it belongs to.
- `build_number`: The build it is about; null when it is about a mod's version.
- `project_id`: The Modrinth project id of the mod it is about; null when it is about a build.
- `version_id`: The Modrinth version id of that mod; null when it is about a build.
- `version_number`: That version's number, for people to read; null when it is about a build.
- `server_id`: The `_id` of the server where it was seen; null when none was named.
- `server_name`: That server's name when the note was written.
- `verdict`: What it says: `works`, `fails`, `issues` (works with problems) or `untested`.
- `text`: The comment, in the author's words.
- `error`: The error the author pasted, cut to length and with secrets masked; null when none, and left out by `note_find`.
- `author`: Who wrote it; only the author edits it.
- `at`: When it was written.
- `edited_at`: When it was last edited; null if never.
- `previous`: What it said before each edit, oldest first.
- `archived`: Whether its author archived it: it is kept, and listed only when archived notes are asked for.
- `rev`: Its revision, raised by each write: an edit sends the one it read, and is refused with 409 if another write came first.
- `key`: The key the note was sent with: sending the same key again answers this note instead of making a second one.

## VersionOption

- `version_id`: The Modrinth version id.
- `version_number`: Its version number, for people to read.
- `channel`: Its channel: `release`, `beta` or `alpha`.
- `published`: When Modrinth published it; the Unix epoch when not known.
