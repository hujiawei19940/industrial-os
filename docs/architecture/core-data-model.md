# Core Data Model Architecture Proposal

**Status:** Proposed for review; no models or migrations are implemented by this document.

## 1. Scope and current backend

The backend is a small FastAPI foundation. `backend/app/main.py` registers the health router; `backend/app/core/database.py` creates a SQLAlchemy 2.x engine and yields a connection; and `backend/app/core/config.py` reads PostgreSQL settings. `backend/requirements.txt` pins FastAPI, SQLAlchemy 2.0, psycopg 3, Pydantic Settings, and test dependencies. There are no domain models, Alembic dependency/configuration, or domain migrations yet. The README describes a modular monolith and planned tenant-aware boundaries.

This proposal introduces the minimum shared business model for organizations, users, product definitions, component definitions, replacement inventory definitions, and individual physical assets. It also recommends three supporting relations: organization memberships, explicit spare-part fitments, and asset history. Those relations make authorization, compatibility, and lifecycle requirements representable without embedding them in product names or free-text fields.

## 2. Modeling principles

- Use UUID primary keys for externally referenced business records. Generate them in the application or with PostgreSQL `gen_random_uuid()` consistently.
- Store timestamps as `timestamptz` in UTC. Use `created_at` and `updated_at` on mutable records. Use `deleted_at` only if product policy requires soft deletion; never use it as a substitute for retention rules.
- Keep product definitions separate from assets: a `Product` is a model/type; an `Asset` is one identifiable physical unit with its own serial and lifecycle.
- Treat Product as a platform-shared catalog. Components, `product_components`, `spare_parts`, `assets`, and operational records belong to their respective Organization and remain scoped to that tenant. Reuse component records within an organization instead of copying component descriptions onto every product mapping.
- Put explicit foreign keys and database constraints behind relationships. Do not rely on application validation alone for tenant consistency or uniqueness.
- Prefer normalized columns for fields used to filter, join, report, or constrain. Use JSONB only for bounded, optional metadata whose keys are not a stable cross-industry contract.

## 3. Entities and tables

The names below are proposed PostgreSQL table names. `id`, `created_at`, and `updated_at` are conventional unless noted.

### `organizations`

A SaaS tenant and data-ownership boundary for records entered into the platform. An organization can represent a manufacturer, fleet operator, service provider, or supplier; organization type/role can be modeled as a controlled value or capability when the business rules are settled. `organization_id` identifies the tenant that owns and scopes the platform record. It does **not** assert legal title to a physical device, nor does it necessarily identify its manufacturer, operator, custodian, or service provider.

| Field | Type / rule | Purpose |
|---|---|---|
| `id` | UUID PK | Stable tenant identifier |
| `name` | text, not null | Display name |
| `slug` | text, not null, unique | Stable human-readable identifier; normalize to lowercase |
| `status` | text/enum, not null, default `active` | Tenant access/lifecycle status |
| `created_at`, `updated_at` | timestamptz, not null | Audit timestamps |

### `users`

A login identity, independent of any one tenant. Email uniqueness is global for the first version; if identity federation or shared email accounts require a different policy, revise before implementation. Store a normalized email value and authentication-provider subject or password material according to the chosen authentication design; never store plaintext passwords.

| Field | Type / rule | Purpose |
|---|---|---|
| `id` | UUID PK | Stable user identifier |
| `email` | text, not null | User-facing email |
| `email_normalized` | text, not null, unique | Case/whitespace-normalized identity key |
| `display_name` | text, not null | User-facing name |
| `status` | text/enum, not null, default `active` | Account lifecycle |
| `created_at`, `updated_at` | timestamptz, not null | Audit timestamps |

Authentication credentials, MFA factors, and external identity-provider links should be separate security-focused tables/modules if needed. Do not put a single `organization_id` on `users`: users may belong to multiple organizations.

### `organization_users`

Tenant membership and authorization scope. This is the join between `organizations` and `users`.

| Field | Type / rule | Purpose |
|---|---|---|
| `organization_id` | UUID FK, not null | Tenant |
| `user_id` | UUID FK, not null | User identity |
| `role` | text/enum, not null | Initial organization role, e.g. `owner`, `admin`, `member`, `viewer` |
| `status` | text/enum, not null, default `active` | Invitation/membership lifecycle |
| `created_at`, `updated_at` | timestamptz, not null | Membership audit timestamps |

Primary key `(organization_id, user_id)`. If invitations are required, model pending invitations separately with expiry and a hashed token; do not create an active user membership merely to represent an invitation.

### `products`

A platform-shared product model/type record. Any organization can reference the same Product; it is not a physical device and is not owned by an individual tenant. The shared catalog is centrally governed, while tenant-specific assets and product-component mappings remain organization-scoped. Generic fields should cover many industries.

| Field | Type / rule | Purpose |
|---|---|---|
| `id` | UUID PK | Product definition identifier |
| `code` | text, not null, unique | Centrally assigned catalog code identifying a simple product model |
| `name` | text, not null | Model name |
| `description` | text, nullable | General description |
| `manufacturer_name` | text, nullable | Descriptive manufacturer label; not the catalog owner |
| `status` | text/enum, not null, default `active` | Catalog lifecycle |
| `attributes` | JSONB, not null, default `{}` | Optional non-contractual metadata only |
| `created_at`, `updated_at` | timestamptz, not null | Audit timestamps |

`code` is unique across the shared catalog and is a platform catalog identifier, not a manufacturer's part/model code. `manufacturer_name` remains descriptive. The first version records a simple product model and does not require the code to distinguish production year, battery capacity, or controller configuration. Do not put serial number here. The MVP does not introduce a separate `ProductRevision` system.

### `components`

A functional part or subsystem definition reusable by multiple products in the same organization. It is not necessarily separately purchasable or serviceable.

| Field | Type / rule | Purpose |
|---|---|---|
| `id` | UUID PK | Component definition identifier |
| `organization_id` | UUID FK, not null | Owning tenant |
| `code` | text, not null | Organization-assigned component code |
| `name` | text, not null | Functional name, e.g. battery pack or brake assembly |
| `description` | text, nullable | General description |
| `category` | text, nullable | Broad, cross-industry classification |
| `manufacturer_name` | text, nullable | Optional supplier/manufacturer label |
| `attributes` | JSONB, not null, default `{}` | Optional metadata not yet promoted to a stable field |
| `created_at`, `updated_at` | timestamptz, not null | Audit timestamps |

Unique `(organization_id, code)`. Avoid copying component descriptions and identifiers to each product; the product-component relation carries product-specific context.

### `product_components`

An organization-specific bill-of-materials or functional composition mapping between a shared product definition and a component definition owned by that organization. Organizations can maintain their own simple mappings for the same shared Product. A row means the component belongs to that product for the declared applicability label. Product/component membership alone does not establish that a replacement item is compatible.

| Field | Type / rule | Purpose |
|---|---|---|
| `id` | UUID PK | Relation identifier, useful for fitment references |
| `organization_id` | UUID FK, not null | Tenant and cross-reference consistency |
| `product_id` | UUID FK, not null | Shared product definition |
| `component_id` | UUID FK, not null | Functional component definition |
| `quantity` | numeric, not null, default `1`, check `> 0` | Count/amount in the product |
| `position` | text, nullable | Location/role, e.g. front brake |
| `revision` | text, nullable | Optional applicability label only; not a controlled ProductRevision entity or complete revision history |
| `notes` | text, nullable | Product-specific assembly notes |
| `created_at`, `updated_at` | timestamptz, not null | Audit timestamps |

Uniqueness rule: at most one row per `(organization_id, product_id, component_id, revision, position)`. `revision` is an optional applicability label only, not a ProductRevision entity or complete revision control; `position` is an optional location/role. PostgreSQL's ordinary UNIQUE constraint treats NULL values as distinct, so a plain unique constraint would allow duplicate rows whenever either nullable field is NULL. PostgreSQL 15 and later support `UNIQUE NULLS NOT DISTINCT` for the intended behavior. Because the deployed PostgreSQL version is not established, use either that feature after confirming the version, or four partial unique indexes covering both fields non-NULL, revision NULL, position NULL, and both NULL. This makes NULL values compare as one absence for this key. The MVP does not implement complex BOM versioning or history. Index `(organization_id, product_id)` and `(organization_id, component_id)`.

### `spare_parts`

A serviceable and potentially purchasable replacement item. It is a distinct record from a functional component: one component may have several approved spare parts (for example, superseding versions or multiple suppliers), and some spare parts may service more than one component. Keep purchasing and inventory facts here only if this product scope needs them.

| Field | Type / rule | Purpose |
|---|---|---|
| `id` | UUID PK | Replacement-item identifier |
| `organization_id` | UUID FK, not null | Owning tenant |
| `part_number` | text, not null | Organization-assigned part number |
| `name` | text, not null | Service-facing item name |
| `description` | text, nullable | General description |
| `manufacturer_name` | text, nullable | Manufacturer label |
| `unit_of_measure` | text, nullable | E.g. `each`; standardize if used for quantities |
| `status` | text/enum, not null, default `active` | Catalog lifecycle |
| `attributes` | JSONB, not null, default `{}` | Optional non-contractual metadata |
| `created_at`, `updated_at` | timestamptz, not null | Audit timestamps |

Unique `(organization_id, part_number)`. Purchase price, supplier offers, stock balances, and service procedures have different lifecycles and should become separate procurement, inventory, or service module records rather than columns here when those capabilities are introduced.

### `spare_part_compatibilities`

An explicit fitment assertion connecting a replacement item to a product-component application. This records compatibility directly; neither names nor text search imply compatibility. A row should be created only from an approved source/process, with provenance and applicability captured where required.

| Field | Type / rule | Purpose |
|---|---|---|
| `id` | UUID PK | Fitment assertion identifier |
| `organization_id` | UUID FK, not null | Tenant boundary |
| `spare_part_id` | UUID FK, not null | Replacement item |
| `product_component_id` | UUID FK, not null | Exact component application on a product |
| `compatibility_status` | text/enum, not null | e.g. `approved`, `conditional`, `rejected` |
| `conditions` | text or JSONB, nullable | Explicit limitations (revision, market, build range, etc.) |
| `source` | text, not null | Required provenance, such as engineering approval, supplier catalog, or approved import; identify the source sufficiently to audit the assertion |
| `source_reference` | text, nullable | Optional document/catalog/import reference |
| `created_at`, `updated_at` | timestamptz, not null | Assertion audit timestamps |

Unique `(organization_id, spare_part_id, product_component_id)` for the first-version current assertion. `source` is mandatory so each compatibility decision has provenance. The first version does not implement a separate compatibility-version/history system; updates replace the current assertion, with `updated_at` indicating its latest edit. If audit-grade decision history or multiple simultaneous source assertions become requirements, add an explicit assertion/history model in a later scope. A component-wide compatibility relation can be added if the business explicitly confirms fitment is independent of product/configuration context.

### `assets`

One physical device or other individually tracked unit. An Asset may have no `serial_number` when the serial is temporarily unknown or cannot be obtained. Each Asset belongs to its tenant organization and can reference a shared Product regardless of which organization contributed that catalog entry. Current lifecycle state is queryable here; transitions/history are recorded in `asset_events`.

| Field | Type / rule | Purpose |
|---|---|---|
| `id` | UUID PK | Physical-unit record identifier |
| `organization_id` | UUID FK, not null | Tenant that owns this asset record and scopes access; not necessarily the device's legal owner |
| `product_id` | UUID FK, not null | Shared product model/type |
| `serial_number` | text, nullable | Unit identifier supplied by manufacturer/owner; may be unavailable or not assigned when first recorded |
| `status` | text/enum, not null | Current lifecycle state, e.g. `commissioned`, `in_service`, `maintenance`, `retired` |
| `commissioned_at` | timestamptz, nullable | Start of service, if applicable |
| `location` | text, nullable | Simple current location; introduce a location entity if operationally managed |
| `attributes` | JSONB, not null, default `{}` | Limited unit-specific metadata |
| `created_at`, `updated_at` | timestamptz, not null | Audit timestamps |

Allow `serial_number` to be NULL in the initial proposal so an asset can be recorded before its identifier is known or when the manufacturer does not provide one. Enforce uniqueness only for present serials with a partial unique index on `(organization_id, serial_number) WHERE serial_number IS NOT NULL`; reject empty/whitespace-only values or normalize them to NULL. Normalize serial case/whitespace consistently if identifiers are case-insensitive. Whether serials are globally unique, unique per manufacturer, or only unique within the tenant remains a Product Owner decision. Index `(organization_id, product_id)` and `(organization_id, status)`. Do not infer the installed component or part configuration from the product bill of materials; actual as-built/as-maintained configuration needs a separate asset-component installation relation if required.

### `asset_events` (recommended supporting table)

Append-oriented history of lifecycle and operational identity events for an asset. It enables the required lifecycle history without an unbounded JSON field or loss of prior states.

| Field | Type / rule | Purpose |
|---|---|---|
| `id` | UUID PK | Event identifier |
| `organization_id` | UUID FK, not null | Tenant consistency |
| `asset_id` | UUID FK, not null | Physical asset |
| `event_type` | text/enum, not null | E.g. commissioned, status changed, transferred, retired |
| `occurred_at` | timestamptz, not null | Business event time |
| `recorded_at` | timestamptz, not null | System-recorded time |
| `from_status`, `to_status` | text, nullable | State transition values where relevant |
| `details` | JSONB, not null, default `{}` | Small event-specific facts, not the canonical current state |
| `actor_user_id` | UUID, nullable | User responsible, if known; composite FK to organization membership |

Add composite FK `(organization_id, actor_user_id)` to `organization_users (organization_id, user_id)` so a non-NULL actor must be a member of the same tenant as the event. The existing user FK on `organization_users` then establishes the user identity. A nullable actor is permitted; under the usual MATCH SIMPLE behavior the composite FK is not checked when `actor_user_id` is NULL. The FK proves membership exists, not that it was active at event time; enforce active membership when recording an event if required. Index `(organization_id, asset_id, occurred_at DESC)`. Keep events append-only at the application policy level. Decide whether history is a complete audit trail or only domain lifecycle events before implementation.

## 4. Relationship diagram

```mermaid
erDiagram
    ORGANIZATIONS ||--o{ ORGANIZATION_USERS : has
    USERS ||--o{ ORGANIZATION_USERS : joins
    ORGANIZATIONS ||--o{ COMPONENTS : owns
    ORGANIZATIONS ||--o{ SPARE_PARTS : owns
    ORGANIZATIONS ||--o{ ASSETS : owns
    ORGANIZATIONS ||--o{ PRODUCT_COMPONENTS : defines_mapping
    PRODUCTS ||--o{ PRODUCT_COMPONENTS : contains
    COMPONENTS ||--o{ PRODUCT_COMPONENTS : appears_in
    PRODUCTS ||--o{ ASSETS : model_of
    PRODUCT_COMPONENTS ||--o{ SPARE_PART_COMPATIBILITIES : fitment_target
    SPARE_PARTS ||--o{ SPARE_PART_COMPATIBILITIES : compatible_part
    ASSETS ||--o{ ASSET_EVENTS : history
    ORGANIZATION_USERS o|--o{ ASSET_EVENTS : actor_membership
```

The database-level tenant constraints should ensure organization-scoped association rows connect records from the same tenant. Product is the deliberate exception: it is a shared platform catalog row and can be referenced by records from many organizations. The diagram shows the conceptual relations; foreign keys described below enforce these rules.

## 5. Keys, constraints, and indexes

### Tenant-safe foreign keys

Give each tenant-owned table both a primary key `id` and a unique key `(organization_id, id)`. Tenant-owned references should use composite foreign keys for tenant-owned targets: `product_components` should reference its Component using `(organization_id, component_id)`, and its Product using a normal FK to the shared `products.id`. `spare_part_compatibilities` should use tenant-safe FKs to the SparePart and ProductComponent. `assets` and `asset_events` should use tenant-safe FKs to tenant-owned Asset records. Asset's `product_id` is a normal FK to shared `products.id`, with no same-tenant constraint. For `asset_events.actor_user_id`, use `(organization_id, actor_user_id) REFERENCES organization_users (organization_id, user_id)`; retain nullable actor semantics as described above.

`organization_users` is the membership boundary and uses `(organization_id, user_id)` as its primary key. Its organization FK is direct; the user is globally scoped. All tables should define FK delete behavior deliberately. Prefer `RESTRICT`/`NO ACTION` for business catalog records and history; cascade only for pure join rows when deletion policy permits. Tenant deletion should normally be a controlled lifecycle/offboarding workflow, not an accidental cascade.

### Core checks and uniqueness

- `organizations.slug` unique; normalize before persistence.
- `users.email_normalized` unique; normalize consistently.
- `products`: globally unique shared-catalog `code`; Product has no `organization_id`.
- `components`: unique `(organization_id, code)`.
- `spare_parts`: unique `(organization_id, part_number)`.
- `assets`: partial unique index `(organization_id, serial_number) WHERE serial_number IS NOT NULL`; reject empty serials or normalize them to NULL.
- `product_components`: tenant-safe product/component FKs; positive quantity; unique `(organization_id, product_id, component_id, revision, position)` treating NULLs as equal. PostgreSQL 15+ offers `NULLS NOT DISTINCT`; for an unknown/older version, create four partial unique indexes partitioned by whether `revision` and `position` are NULL.
- `spare_part_compatibilities`: tenant-safe FKs to the spare part and the exact product-component row; prevent duplicate current assertions according to fitment versioning policy.
- The first version does not use effective-date intervals for BOM or fitment history; introduce interval checks only if a later approved design adds such fields.
- Use check constraints for enum-like values only if values are stable and database/application ownership is clear. PostgreSQL enums are less convenient to evolve; text plus check constraint or lookup tables may be more appropriate early.

### Indexes

Foreign keys do not automatically get useful indexes on their referencing columns. Add indexes for common tenant-scoped traversal and filtering:

- `status` on shared products, and `(organization_id, status)` on spare parts and assets, where list/filter APIs need them.
- `(organization_id, product_id)` and `(organization_id, component_id)` on product_components.
- `(organization_id, spare_part_id)` and `(organization_id, product_component_id)` on spare_part_compatibilities.
- `(organization_id, asset_id, occurred_at DESC)` on asset_events.
- Membership reverse lookup `(user_id, status)` on organization_users.
- Add indexes only for observed query patterns; avoid speculative JSONB GIN indexes until queries require them.

## 6. Organization ownership and multi-tenant isolation

Put `organization_id` on all organization-owned business records: components, spare parts, assets, product-component mappings, compatibility assertions, and asset events. It identifies the SaaS tenant that owns/scopes that record, not legal ownership of a device. Product is intentionally excluded: `products` is a shared platform catalog with a globally unique catalog code and no tenant column. Any tenant may reference its Product rows. Shared catalog write access should be limited to the platform's catalog governance process; organizations cannot modify another tenant's data because Product itself is platform-owned/shared and tenant operational data remains separately scoped. Put no single `organization_id` on a user because users may belong to multiple tenants.

For every request, resolve the authenticated user and active organization membership, then scope reads and writes of organization-owned records to that organization. Never accept a tenant ID from request data as sufficient authorization. Use composite tenant FKs as a second integrity boundary. Shared Product rows are readable across organizations; writes to them are governed centrally. Evaluate PostgreSQL row-level security (RLS) for organization-owned business data as defense in depth after connection-pooling and transaction-local tenant context are designed; RLS is not a substitute for correct application authorization and should not be introduced casually with a shared connection pool.

Product is a platform-shared catalog; it is deliberately not tenant-owned. Components, spare parts, product-component mappings, assets, inventory, and work orders are organization-scoped business data and must not be shared across tenants implicitly. Assets reference shared Products by ID while remaining owned/scoped by their own `organization_id`. `organization_id` is not the device's legal owner. Legal owner, operator, custodian, and service provider should be modeled separately if the business needs those roles or their history. This version does not include organization-specific sharing grants for business records.

## 7. Generic core and industry extensions

Keep the core tables meaningful across industries:

- **Generic core:** organization, membership, product identity, functional component, replacement item, product-component composition, asset identity, status, timestamps, and traceable relations.
- **E-Mobility extension examples:** product battery chemistry/capacity, motor rating, controller firmware family, frame/wheel configuration; component voltage/current ratings; vehicle-specific regulatory classification; battery health and charging telemetry. These should live in e-mobility-owned extension tables or domain modules when they need validation, querying, reporting, or lifecycle rules.
- **Future industry examples:** energy storage chemistry/ratings, appliance energy labels, consumer-electronics radio certifications. Each belongs to an industry extension, not nullable columns on the shared Product table.

Recommended pattern: extension tables keyed to a core row (`product_id` or `component_id`) with a one-to-one FK for subtype data, or industry-owned domain tables for many-to-one/transactional records. Keep extension migrations and business logic within their modules while referencing core IDs through explicit FKs. Use JSONB for temporary/imported details or low-value optional metadata only; do not build a permanent EAV system or hide fields needed for compatibility, sustainability calculations, or compliance in arbitrary JSON.

### Future operational extensions (outside the first core implementation)

- **Asset Component Installation:** a time-bounded relation recording which component or serialized subassembly is installed on an asset, its position, install/remove events, and provenance. This captures as-built/as-maintained configuration; it is not implied by the product BOM.
- **Inventory:** inventory locations, balances, receipts/issues, lots/serial tracking, reservations, and organization-specific stock movements. Keep stock quantities and supplier offers out of the `spare_parts` catalog definition.
- **Work Orders:** maintenance/repair work orders, tasks, labor, parts consumed, status transitions, and links to assets and installed components. These belong in an operations/service module and may reference spare parts without changing the core fitment model.

These are roadmap considerations only and are not part of the current core model implementation scope.

## 8. SQLAlchemy and Alembic organization

The repository currently has only `backend/app/core` and `backend/app/modules/health.py`; these are recommendations for a future implementation, not changes made here.

- Put shared declarative base, naming convention, and database session infrastructure under `backend/app/core/db/` (or an equivalent small core database package). Use SQLAlchemy 2.0 typed declarative mappings (`Mapped[...]`, `mapped_column`) and explicit schema-level constraints.
- Group models by bounded module, for example `backend/app/modules/identity/models.py` for users/memberships, `catalog/models.py` for products/components/parts/fitments, and `assets/models.py` for assets/events. Avoid one monolithic models file as modules grow. Keep cross-module relationships explicit and avoid import cycles by central model registration or string relationship targets.
- The current `get_db_connection()` yields a Core `Connection`; ORM work will likely need a request-scoped `Session` dependency with transaction boundaries, while health checks may continue using a connection. Choose and document commit/rollback ownership before implementing write endpoints.
- Add Alembic and its configuration only as a separate implementation task. Use one migration environment for the modular monolith and organize revision files by sequence, with descriptive names; migrations are global schema history even when authored by separate modules. Establish naming conventions for indexes, unique constraints, and foreign keys before the first revision. Set `target_metadata` to the complete metadata after all model modules are imported.
- Review autogenerated migrations manually, especially for composite tenant FKs, partial/NULL uniqueness, constraints, data backfills, and destructive operations. Do not let multiple module teams create independent migration heads for one shared database without an explicit merge/release process.

## 9. Design decisions and trade-offs

1. **Shared Product catalog, tenant-isolated operations.** Product definitions are centrally shared and readable by all organizations. Assets can reference them across tenant boundaries. Components, organization-specific BOM mappings, spare parts, compatibility assertions, and operational records remain tenant-scoped and use tenant-safe references where both sides are organization-owned.
2. **Global users plus organization memberships.** One person can work with several companies. Membership and role changes are independent of authentication identity.
3. **Product and asset are distinct.** Product stores model-level information; serial number and lifecycle belong to a physical asset.
4. **Component and spare part are distinct.** A functional component is a product composition concept; a spare part is a serviceable/purchasable catalog item. They have a many-to-many, explicit compatibility relation through a product-component application.
5. **Compatibility is recorded, never inferred.** A fitment assertion targets an organization-specific product-component row and carries a required source, conditions, and status. This is more precise than matching product/component/part names, though it requires a governed data-entry process.
6. **Lifecycle current state plus event history.** `assets.status` supports efficient current-state queries; `asset_events` records transitions. The application must keep them consistent transactionally.
7. **JSONB is constrained to flexible metadata.** This gives early flexibility but can become an ungoverned schema. Promote stable, reportable fields into typed columns or extension tables.

## 10. Risks and open Product Owner decisions

Resolve these before implementation where they affect keys or workflow:

1. **Shared Product catalog governance.** Who may create, correct, merge, or retire shared Product entries, and how should duplicate models be reconciled? The data model assumes platform-level governance and global catalog codes.
2. **What is the source of serial uniqueness?** Is a serial unique globally, per manufacturer, or only within a tenant organization? Is manufacturer and serial both required to identify an asset, and is allowing an initially unknown serial acceptable?
3. **What exactly is a component?** Can a component contain subcomponents? Does the simple organization-specific BOM need alternates or applicability rules beyond the optional label?
4. **What defines fitment approval?** Which users/roles may approve it? Must source documents, evidence, approval actor, and supersession history be retained beyond the required source/reference fields and current assertion?
5. **What is asset legal ownership vs operational responsibility?** Manufacturer, lessor, fleet operator, service center, and current custodian can differ. This may require time-bounded asset organization assignments instead of a single legal owner field.
6. **What lifecycle states and history guarantees are required?** Define allowed state transitions, whether events must be immutable, and retention/audit requirements.
7. **How should user identity work?** Global email uniqueness, SSO, customer-managed domains, invitations, service accounts, and role granularity need an identity policy.
8. **Which regulatory/sustainability data is in scope first?** Battery passport, repairability, material composition, energy consumption, and emissions may need dedicated extension modules and provenance, not generic attributes.
9. **How much tenant isolation is required?** Confirm whether application scoping plus composite FKs is sufficient initially or PostgreSQL RLS is required by customer/security commitments.
10. **What are delete and retention rules?** Define archival, anonymization, legal hold, and tenant offboarding before enabling cascading deletes or soft-delete semantics.

## 11. Suggested implementation sequence

After the remaining Product Owner decisions, establish shared Product catalog governance and tenant isolation, then implement organization-specific components/BOM mappings and spare-part compatibility, followed by assets and event history. Add SQLAlchemy models and Alembic revisions in a separate implementation task. Start with a small set of stable enums/status values and explicit constraints, then add industry extension tables only when the initial E-Mobility fields and validation rules are agreed.
