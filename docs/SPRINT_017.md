# AEGIS OS
# Sprint 017
## Knowledge Search Filters

Version: v0.17.0-alpha

Status: Planned

---

# Sprint Metadata

Sprint Type:

Runtime Enhancement

Primary Components:

- AEGIS Runtime
- Knowledge Search

Risk Level:

Low

Backward Compatibility:

Required

Migration Required:

No

Documentation Required:

Yes

Runtime Impact:

Medium

Foundry Impact:

None

Knowledge Pack Impact:

None

---

# Sprint Goal

Improve Runtime search by adding simple keyboard-driven filters while preserving the existing search experience.

---

# Objectives

Allow operators to narrow search results by scope.

Keep search fast.

Preserve indexed metadata-first behavior.

Preserve existing search results when no filter is active.

---

# Filters

Support simple search prefixes:

```text
pack:fema generator
tag:power outage
title:evacuation
body:generator
meta:fema