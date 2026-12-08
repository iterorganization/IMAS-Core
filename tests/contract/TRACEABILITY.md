# Contract-suite traceability matrix

This matrix — not line coverage — is the **primary definition of
"comprehensive."** It has **one row per capability of the C ABI, across all
three Audiences** (User, Backend implementer, Plugin author), grouped by Part
and Cluster. The Source column names the function, class or file that
implements the capability. A capability with no row here is an omission in
*this file*, not an untested capability that is silently fine — the point of the enumeration is that "done"
is a checkable list.

Status vocabulary:

- **covered** — an intended-contract test asserts the behavior and passes.
- **covered (indirect)** — a Backend-implementer / lower-layer capability with
  no C-ABI seam of its own (the suite binds only the C ABI and does not link
  the C++ `Backend` classes), asserted through its sole ABI-observable
  consequence, or a User capability exercised as an asserted dependency of another test (e.g. every
  round trip asserts its `al_close_pulse` returns 0). The residual, un-asserted
  modes/paths are named in the row's Test(s)/notes cell.
- **xfail** — a genuine defect; the test asserts the *correct* behavior and is
  expected-fail (`DISABLED_` + a paired current-behavior tripwire).
  Flipping to pass means someone fixed it.
- **gap** — not tested, and *terminal*: reachable in principle but out of this
  suite's scope (e.g. needs infrastructure this test target doesn't have), or
  genuinely not observable through the C ABI at all. Each terminal gap says
  which, explicitly, so "gap" here never means "silently fine."

Line coverage (`gcov`/`lcov`) is a secondary signal only: a rewrite may
restructure lines but must still satisfy every row here.

Test IDs are GoogleTest `Suite.Case` names as registered in CTest; run one with
`ctest -R <id>` or `contract_tests --gtest_filter=<id>`. Parametrized cases
carry a `/<Backend>` (or `/<Backend>_<Type>_r<rank>`) suffix per instance.

> **Note on the Unit / Integ. columns.** They classify each test by *substrate*
> (pure lookups and Memory round trips are unit; on-disk
> backends are integration). This taxonomy is now enforced as CTest **labels**
> (`CMakeLists.txt`): every case carries `contract`, plus `unit` or `integration`
> by substrate, so `ctest -L unit` runs the fast hermetic subset (no on-disk
> backend) and `ctest -L integration` runs the on-disk tier. The label split
> needs CMake ≥ 3.22 (`gtest_discover_tests(TEST_FILTER …)`); on the declared
> 3.21 floor it falls back to the single `contract` label.

## Coverage status

The suite covers the **data-path, introspection, structured-data surface,
plugin-management surface, and Plugin-author audience** end to end and pins
the defects found along the way (twenty xfails, each with a paired
current-behavior tripwire). The last rows to close were:

- **Ownership**: `al_context_info`, `al_get_occurrences`'s
  `*occurrences_list`, and `al_list_filled_paths`'s list+strings are pinned
  malloc/free (`ContextInfo.*`, `Occurrences.*`,
  `CapabilityMatrix.ListFilledPathsPositiveOrRefused`).
  `al_build_uri_from_legacy_parameters`'s `*uri` gets its own explicit pin
  (`UriOwnership.CallerFreesBuiltUri`), rather than only incidental
  free()s inside the `al_contract::build_uri` test helper.
- **MAXDIM**: resolved empirically — plugin-parameter `dim`/`size` on
  `al_setvalue_parameter_plugin` is **not** bounded by MAXDIM; the core
  passes it through to the plugin unchecked
  (`PluginTest.SetValueGenericAcceptsDimAboveMaxdim`).
- **Plugin-author audience (Part 3)**: low-level reentry (`PluginReentry.*`),
  action-lifecycle data interception
  (`PluginTest.BoundPluginIntercepts{Write,Read}InsteadOfBackend`), provenance
  + `al_write_plugins_metadata`
  (`PluginTest.WritePluginsMetadataStoresBoundPluginProvenance`), and readback
  binding (`ReadbackPlugins.*`, with `test_plugin_fixture.cpp` extended to
  opt into readback capability for one path via
  `AL_CONTRACT_PLUGIN_READBACK_PATH`) are now all covered.
- **Two rows stay `gap`, by design, not omission**: Backend `getVersion`
  drift and `initDataInterpolationComponent` — see their rows in Part 2 for
  why each is a legitimate terminal gap rather than a deferred one.

---

# Part 1 — User (HLI implementer) audience

## Cluster 1 — Pulse lifecycle

| Capability | Source | Unit | Integ. | Test(s) — and residual | Status |
|---|---|:--:|:--:|---|---|
| `al_begin_dataentry_action` opens a data entry from a URI | `al_lowlevel.h` | ✓ (Memory) | ✓ (HDF5, ASCII) | `FORCE_CREATE_PULSE` asserted OK in every suite. `OPEN_PULSE` fails when absent / `FORCE_OPEN_PULSE` creates when absent / `OPEN_PULSE` succeeds once present / `CREATE_PULSE` refuses an existing pulse (HDF5, Memory): `Backends/DataEntryModes.*` | covered |
| ↳ ASCII's `CREATE_PULSE` has no existence guard — **silently overwrites/truncates an existing pulse** instead of refusing it | `AsciiBackend::openPulse` | ✓ | — | `ModeKnownDefects.DISABLED_AsciiCreatePulseFailsWhenAlreadyExists` + tripwire `ModeKnownDefects.AsciiCreatePulseCurrentlyOverwritesSilently` | **xfail** |
| `al_close_pulse` closes (`CLOSE_PULSE`) / erases (`ERASE_PULSE`) | `al_lowlevel.h` | ✓ (Memory) | ✓ (HDF5, ASCII) | `CLOSE_PULSE` asserted `code==0` in every suite | covered (indirect) |
| ↳ `ERASE_PULSE` is not implemented by any always-on backend — **behaves identically to `CLOSE_PULSE`** (none of HDF5/ASCII/Memory's `closePulse` reference their `mode` parameter); a later plain `OPEN_PULSE` on the "erased" pulse still succeeds | `closePulse` in `HDF5Reader`/`HDF5Writer`, `AsciiBackend`, `MemoryBackend` | ✓ (Memory) | ✓ (HDF5, ASCII) | `ErasePulseKnownDefects.DISABLED_{Hdf5,Ascii,Memory}EraseMakesPulseUnopenable` + tripwires `ErasePulseKnownDefects.{Hdf5,Ascii,Memory}EraseCurrentlyLeavesPulseOpenable` | **xfail** |
| `al_context_info` describes a context (pulse/operation/arraystruct); **caller frees `*info`** (verified `malloc`-based) | `al_lowlevel.h` | ✓ | ✓ | `ContextInfo.{NullContextReturnsLiteralString, PulseContextDescribesItsUri, OperationContextDescribesDataobjectAndAccessmode, ArraystructContextDescribesPathAndIndex}` (frees via `free()`) | covered |
| `al_get_backendID` returns the active `BACKEND` for a context | `al_lowlevel.h` | — | ✓ | `GetBackendId.ReturnsTheBackendUsedToOpen` (HDF5 only) | covered |
| ↳ no context-type check — a non-pulse context is `static_cast` (not `dynamic_cast`) to `DataEntryContext*` with no validation, so it **silently "succeeds" with an undefined-behavior value** instead of erroring (confirmed empirically: it does not crash) | `al_get_backendID` (`al_lowlevel.cpp`) | — | ✓ | `GetBackendIdKnownDefects.DISABLED_WrongContextTypeReturnsError` + tripwire `GetBackendIdKnownDefects.WrongContextTypeCurrentlySucceedsViaUnsafeCast` (HDF5 only) | **xfail** |
| `al_build_uri_from_legacy_parameters` builds a URI from legacy params; **caller frees `*uri`** (verified malloc-based) | `al_lowlevel.h` | ✓ | ✓ | `al_contract::build_uri` (asserts OK, frees) drives HDF5·Memory·ASCII in all on-disk suites; ownership pinned explicitly by `UriOwnership.CallerFreesBuiltUri` | covered |
| ↳ must also address the always-on FLEXBUFFERS backend — **throws (`getURIBackend` has no case)** | `DataEntryContext::getURIBackend` | ✓ | — | `RoundTripKnownDefects.DISABLED_BuildUriSupportsFlexbuffers` + tripwire `RoundTripKnownDefects.BuildUriFlexbuffersCurrentlyFails` | **xfail** |

## Cluster 2 — Core data access

The bulk of the storage contract plus the capability-gated ops. Round-trip
oracle = self-consistency; synthetic opaque data, zero DD artifacts. The
round-trip matrix is parametrized over the always-on tier {HDF5, Memory, ASCII, Flexbuffers} × {CHAR,
INTEGER, DOUBLE, COMPLEX} × {scalar → 7-D}; each cell is classified once
as a plain round trip, a documented refusal (paired-negative), or a
genuine defect (expected-fail).

| Capability | Source | Unit | Integ. | Test(s) — and residual | Status |
|---|---|:--:|:--:|---|---|
| `al_begin_global_action` starts a GLOBAL read/write op | `al_lowlevel.h` | ✓ (Memory) | ✓ (HDF5, ASCII) | Vehicle for every round trip: `RoundTrip.*`, `RoundTripMatrix.*`, `VersionSentinel.*`, `CapabilityMatrix.*` (WRITE_OP + READ_OP). `datapath` partial-get is UDA-only (out of always-on scope) | covered |
| `al_begin_slice_action` starts a time-slice op (READ interp; WRITE append via `UNDEFINED_TIME`) | `al_lowlevel.h` | ✓ (Memory) | ✓ (HDF5) | HDF5·Memory positive / ASCII·Flexbuffers refused `BACKEND_ERR`: `CapabilityMatrix.SliceReadPositiveOrRefused`, `CapabilityMatrix.SliceWriteBeginPositiveOrRefused`. Interp modes + missing-interp refusal (`CONTEXT_ERR`): `Hdf5TimeDependent.SliceInterpolationModes`, `Hdf5TimeDependent.SliceReadWithoutInterpModeIsRejected` | covered |
| ↳ WRITE append via `UNDEFINED_TIME` must accumulate — **only the last slice persists in this build** | `al_lowlevel.h` (`al_begin_slice_action`, `UNDEFINED_TIME`) | — | ✓ | `Hdf5SliceAppend.DISABLED_AppendedSlicesAllPersist` + tripwire `Hdf5SliceAppend.OnlyLastAppendedSlicePersists_CurrentBehavior` | **xfail** |
| `al_begin_timerange_action` starts a time-range op (with/without resampling `dtime`) | `al_lowlevel.h` | ✓ (Memory) | ✓ (HDF5) | HDF5 positive (no-resample + LINEAR resample): `Hdf5TimeDependent.TimeRangeReadWithoutResampling`, `…WithResampling`; Memory·ASCII·Flexbuffers refused `LOWLEVEL_ERR`: `CapabilityMatrix.TimeRangeReadPositiveOrRefused` | covered |
| `al_begin_arraystruct_action` starts an AOS op (top-level + nested), write→iterate→read | `al_lowlevel.h` | ✓ (Memory) | ✓ (HDF5) | `Backends/AosMatrix.{TopLevelWriteIterateRead,NestedWriteIterateRead}/{HDF5,Memory}`; Flexbuffers refused (paired-negative, same read-refusal as the round-trip matrix): `…/Flexbuffers` | covered |
| ↳ ASCII's AOS **read** always reports size 0, for any AOS, regardless of what was written — `beginAction`'s `READ_OP` setup consumes the whole file into a random-access lookup map before the AOS-size lookup's sequential cursor ever runs | `AsciiBackend::beginAction`, `AsciiBackend::beginArraystructAction` | ✓ | — | `AosKnownDefects.DISABLED_AsciiAosReadReportsWrittenSize` + tripwire `AosKnownDefects.AsciiAosReadCurrentlyReportsZero`; matrix cells skip via `Backends/AosMatrix.*/ASCII` | **xfail** |
| `al_end_action` ends any context | `al_lowlevel.h` | ✓ (Memory) | ✓ (HDF5, ASCII) | asserted OK in every suite | covered (indirect) |
| `al_write_data` → `al_read_data` round trip preserves value + shape (INTEGER/DOUBLE/COMPLEX scalar→7-D on HDF5·Memory·ASCII; CHAR scalar/1-D/2-D on HDF5·ASCII, all ranks on Memory) | `al_lowlevel.h` | ✓ (Memory) | ✓ (HDF5, ASCII) | `Backends/RoundTripMatrix.ReadEqualsWrite/*`; generator `al_contract.h` `synth_value`/`synth_buffer`/`shape_for_rank` | covered |
| ↳ Flexbuffers must-refuse column (serializer, not a pulse store): write accepted, read refused, every datatype × shape | `flexbuffers_backend.cpp` | — | ✓ | `…/Flexbuffers_*_r{0..7}` (paired-negative) | covered |
| ↳ CHAR > 2-D refused (documented "not implemented") on HDF5·ASCII | `al_lowlevel.h` | — | ✓ | `…/{HDF5,ASCII}_CHAR_r{3..7}` (paired-negative) | covered |
| ↳ CHAR scalar (dim 0) must round-trip — **HDF5 crashes** | HDF5 backend (`src/hdf5/`) | — | ✓ | `RoundTripKnownDefects.DISABLED_Hdf5CharScalarRoundTrips` + tripwire `RoundTripKnownDefectsDeath.Hdf5CharScalarCurrentlyCrashes` | **xfail** |
| ↳ numeric at MAXDIM (rank 7) must round-trip — **ASCII corrupts (DOUBLE/COMPLEX) / aborts (INTEGER)** | `ascii_backend.cpp` | — | ✓ | `RoundTripKnownDefects.DISABLED_Ascii{Integer,Double,Complex}MaxdimRoundTrips` + tripwires `RoundTripKnownDefectsDeath.AsciiIntegerMaxdimCurrentlyAborts`, `RoundTripKnownDefectsDeath.Ascii{Double,Complex}MaxdimCurrentlyCorrupts` (death-test children: corruption *or* crash keeps them green — the overrun's manifestation is machine-dependent) | **xfail** |
| `al_delete_data` at signal / structure / DATAOBJECT-root granularity | `al_lowlevel.h` | ✓ (Memory) | ✓ (HDF5) | Support is disjoint per backend, none implement all three (see xfail rows below): `Backends/DeleteMatrix.{LeafDeleteRemovesJustTheLeaf,StructureDeleteRemovesWholeSubtree}/Memory` (leaf + structure genuinely work only on Memory), `…/RootDeleteRemovesWholeOccurrence/HDF5` (root genuinely works only on HDF5, which ignores `path` and always removes the whole occurrence) | covered |
| ↳ HDF5 ignores `path` for leaf/structure delete — **any delete call removes the whole occurrence**, not just the named field | `HDF5Writer::deleteData` | — | ✓ | One tripwire covers both defective granularities, since there is no leaf-vs-structure branch to differ (`HDF5Writer::deleteData` never receives a path at all): `DeleteKnownDefects.DISABLED_Hdf5LeafDeleteLeavesSiblingIntact` + tripwire `DeleteKnownDefects.Hdf5LeafDeleteCurrentlyWipesWholeOccurrence`; matrix cells skip via `Backends/DeleteMatrix.{Leaf,Structure}*/HDF5` | **xfail** |
| ↳ Memory has no code path for DATAOBJECT-root delete — **a root-granularity delete is silently a no-op** | `MemoryBackend::deleteData` | ✓ | — | `DeleteKnownDefects.DISABLED_MemoryRootDeleteClearsWholeIds` + tripwire `DeleteKnownDefects.MemoryRootDeleteCurrentlyDoesNothing`; matrix cell skips via `Backends/DeleteMatrix.RootDeleteRemovesWholeOccurrence/Memory` | **xfail** |
| ↳ ASCII's `deleteData` is a literal no-op (empty body) at every granularity; Flexbuffers' is too but is not independently ABI-observable (it already refuses every in-session read regardless of delete, so a read-based oracle can't distinguish "delete did nothing" from "this backend never round-trips reads") | `AsciiBackend::deleteData`, `FlexbuffersBackend::deleteData` | ✓ | ✓ | One tripwire covers every granularity on ASCII, since an empty function body has no path-dependent branch to differ: `DeleteKnownDefects.DISABLED_AsciiDeleteRemovesLeaf` + tripwire `DeleteKnownDefects.AsciiDeleteIsCurrentlyANoOp`; matrix cells skip via `Backends/DeleteMatrix.*/ASCII` and `…/Flexbuffers` | **xfail** |
| `al_iterate_over_arraystruct` advances the AOS cursor | `al_lowlevel.h` | ✓ (Memory) | ✓ (HDF5) | Exercised as an asserted dependency of every AOS write/read in `Backends/AosMatrix.*` (top-level and nested, multi-step) | covered (indirect) |
| `al_get_occurrences` lists non-empty occurrences; caller-frees `*occurrences_list` (verified `malloc`-based on both implementing backends) | `al_lowlevel.h` | ✓ (Memory) | ✓ (HDF5, ASCII) | HDF5 and ASCII implement it for real, each against its own occurrence-naming convention (neither transforms `dataobjectname`, so the caller supplies the backend-native form — HDF5: `"<ids>_<N>"`; ASCII: `"<ids>/<N>"`): `Occurrences.{Hdf5,Ascii}ListsWrittenOccurrences`. Memory/Flexbuffers refuse unconditionally (not implemented): `Occurrences.{Memory,Flexbuffers}Refuses` | covered |
| `al_list_filled_paths` lists filled leaf paths; **caller frees list + strings** | `al_lowlevel.h` | ✓ (Memory) | ✓ (HDF5) | HDF5 positive (leaves discoverable, list freed) / Memory·ASCII·Flexbuffers refused `BACKEND_ERR`: `CapabilityMatrix.ListFilledPathsPositiveOrRefused` | covered |

### Equilibrium seed

The deterministic, in-repo single-version equilibrium-seed generator (a
scalar, a timebase-carrying 2-D array, and a constraints AOS — no committed
binary blobs; oracle = a content hash recomputed from the generator functions
themselves, `tests/contract/equilibrium_seed.h`), round-tripped on the three
backends where AOS content is actually readable back within a session.

| Capability | Source | Unit | Integ. | Test(s) | Status |
|---|---|:--:|:--:|---|---|
| Realistic AOS/timebase/HDF5-tensorization shape round-trips exactly | `equilibrium_seed.h` | ✓ (Memory) | ✓ (HDF5, ASCII) | `Backends/EquilibriumSeedMatrix.RoundTripHashMatches/{HDF5,Memory,ASCII}` | covered |

## Cluster 3 — Plugin management

The defect-heavy corner. The register / bind /
unbind / unregister state machine and the `al_setvalue_*` calls are driven
through the C ABI against a real, in-repo loadable plugin
(`test_plugin_fixture.cpp` → `alcontract_plugin.so`, the classic red-green
fixture); every behavior was characterized against the built library, then
classified once. Four defects are pinned as expected-fail with paired
current-behavior tripwires: the two setvalue null-derefs (double + generic,
joining the scaffold's int one), the registered-but-never-bound plugin left
un-destroyed on unregister, and the `dlopen`-failure swallowed assert. The whole
suite is `unit` (in-process registry, no on-disk backend). Readback binding
and `al_write_plugins_metadata` are covered too: `test_plugin_fixture.cpp` has
an env-var-gated readback capability and drove a real put→write-metadata→
unregister→bind_readback_plugins cycle over a Memory-backend pulse (see
their rows below and Part 3).

| Capability | Source | Unit | Integ. | Test(s) — and residual | Status |
|---|---|:--:|:--:|---|---|
| `al_register_plugin` / `al_unregister_plugin` lifecycle (register happy path; register-twice throws; unregister-unknown throws; **framework-gated**) | `LLplugin::registerPlugin`, `LLplugin::unregisterPlugin` | ✓ | — | `PluginTest.{RegisterMakesPluginRegistered, RegisterTwiceReturnsError, UnregisterNeverRegisteredNameReturnsError, UnregisterBoundPluginDestroysIt, RegisterWithFrameworkDisabledReturnsError}` | covered |
| ↳ unregister of a **registered-but-never-bound** plugin must destroy it — **it is left un-destroyed** (`unregisterPlugin` destroy+erase run only inside the `boundPlugins` loop) | `LLplugin::unregisterPlugin` | ✓ | — | `PluginTest.DISABLED_UnregisterNeverBoundPluginDestroysIt` + tripwire `PluginTest.UnregisterNeverBoundPluginLeavesItRegistered_CurrentBehavior` | **xfail** |
| ↳ `register` on an existing-but-unloadable `.so` must report the **dlopen** failure — the failure is guarded only by an `assert`, stripped under `-DNDEBUG` (misleading downstream "Cannot load symbol create"; would `SIGABRT` in an assert-enabled build) | `LLplugin::registerPlugin` | ✓ | — | `PluginTest.DISABLED_RegisterUnloadableSharedLibReportsDlopenFailure` + tripwire `PluginTest.RegisterUnloadableSharedLibSwallowsAssert_CurrentBehavior` | **xfail** |
| `al_bind_plugin` / `al_unbind_plugin` (bind registered OK; bind-unregistered throws; double-bind throws; unbind-unbound silent no-op) | `LLplugin::bindPlugin`, `LLplugin::unbindPlugin` | ✓ | — | `PluginTest.{BindRegisteredPluginSucceeds, BindUnregisteredPluginReturnsError, DoubleBindSamePathReturnsError, UnbindNeverBoundPathIsSilentNoOp}` | covered |
| `al_bind_readback_plugins` / `al_unbind_readback_plugins` (auto-register + auto-bind from stored metadata before a get; auto-unregister after) | `AccessLayerPluginManager::bind_readback_plugins` / `unbind_readback_plugins` | ✓ | — | `ReadbackPlugins.BindReadbackPluginsAutoRegistersAndBindsFromStoredMetadata` — `test_plugin_fixture.cpp` extended to opt into readback capability for one path via `AL_CONTRACT_PLUGIN_READBACK_PATH`; the bind is confirmed indirectly (double-bind now errors) since there is no direct `al_is_plugin_bound` ABI | covered |
| `al_is_plugin_registered` boolean query (true/false; framework-gated) | `LLplugin::isPluginRegistered` | ✓ | — | `PluginTest.{RegisterMakesPluginRegistered, IsPluginRegisteredIsFalseForNeverRegisteredName, IsPluginRegisteredWithFrameworkDisabledReturnsError}` | covered |
| `al_setvalue_parameter_plugin` (generic typed variant) on a registered plugin | `LLplugin::setvalueParameterPlugin` | ✓ | — | `PluginTest.SetValueGenericOnRegisteredPluginSucceeds` | covered |
| ↳ generic variant on an **unregistered** name must error, not crash | `LLplugin::setvalueParameterPlugin` | ✓ | — | `KnownDefects.DISABLED_SetValueGenericUnregisteredPluginReturnsError` + tripwire `KnownDefectsDeath.SetValueGenericUnregisteredPluginCurrentlyCrashes` (SIGSEGV) | **xfail** |
| `al_setvalue_int_scalar_parameter_plugin` on a registered plugin reaches `setParameter` with the right value | `LLplugin::setvalueParameterPlugin` | ✓ | — | `PluginTest.SetValueIntScalarOnRegisteredPluginReachesPlugin` (asserts the value via the plugin's parameter log) | covered |
| ↳ int-scalar variant on an **unregistered** name must error, not crash | `LLplugin::setvalueParameterPlugin` | ✓ | — | `KnownDefects.DISABLED_SetValueIntScalarUnregisteredPluginReturnsError` + tripwire `KnownDefectsDeath.SetValueIntScalarUnregisteredPluginCurrentlyCrashes` (SIGSEGV) | **xfail** |
| `al_setvalue_double_scalar_parameter_plugin` on a registered plugin reaches `setParameter` with the right value | `LLplugin::setvalueParameterPlugin` | ✓ | — | `PluginTest.SetValueDoubleScalarOnRegisteredPluginReachesPlugin` | covered |
| ↳ double-scalar variant on an **unregistered** name must error, not crash | `LLplugin::setvalueParameterPlugin` | ✓ | — | `KnownDefects.DISABLED_SetValueDoubleScalarUnregisteredPluginReturnsError` + tripwire `KnownDefectsDeath.SetValueDoubleScalarUnregisteredPluginCurrentlyCrashes` (SIGSEGV) | **xfail** |
| `al_write_plugins_metadata` (stores bound put-capable plugins' provenance + any readback contribution under `ids_properties/plugins/node`) | `AccessLayerPluginManager::write_plugins_metadata` | ✓ | — | `PluginTest.WritePluginsMetadataStoresBoundPluginProvenance` (Memory backend; verifies stored `path`, `put_operation[]` provenance fields, and an empty `readback[]` for a non-readback-opted-in bind) | covered |

## Cluster 4 — Introspection / diagnostics (the thin unit tier)

Pure lookups: no context, no backend, zero DD artifacts. All **intended
contract** — nothing here is a defect, including the silent `""`.

| Capability | Source | Unit | Integ. | Test(s) | Status |
|---|---|:--:|:--:|---|---|
| `const2str(id)` maps a known constant to its symbolic name | `al_const.cpp` (`const2str`) | ✓ | — | `Introspection.Const2StrMapsKnownConstantsToTheirNames` | covered |
| `const2str` silently returns `""` for an unmapped id (intended) | `al_const.cpp` (`const2str`) | ✓ | — | `Introspection.Const2StrReturnsEmptyForUnmappedId` | covered |
| `const2str` returns `""` for defined-but-unmapped constants (`TIMERANGE_OP`, `FLEXBUFFERS_BACKEND`) | `al_const.cpp` (`const2str`) | ✓ | — | `Introspection.Const2StrReturnsEmptyForDefinedButUnmappedConstants` | covered |
| `err2str(id)` maps a known error code to its name | `al_const.cpp` (`err2str`) | ✓ | — | `Introspection.Err2StrMapsKnownErrorCodesToTheirNames` | covered |
| `err2str` silently returns `""` for an unmapped id | `al_const.cpp` (`err2str`) | ✓ | — | `Introspection.Err2StrReturnsEmptyForUnmappedId` | covered |
| `const2str` / `err2str` are backed by separate maps (two namespaces) | `al_const.cpp` | ✓ | — | `Introspection.Const2StrAndErr2StrUseSeparateMaps` | covered |
| `getALVersion()` returns the compiled AL version string | `al_const.cpp` (`getALVersion`) | ✓ | — | `Introspection.GetALVersionReturnsCompiledVersionMacro`, `…IsDottedNumeric` | covered |
| `getDDVersion()` returns the deprecated sentinel `"!!DEPRECATED!!"` (intended) | `al_const.cpp` (`getDDVersion`), `al_defs.h.in` | ✓ | — | `Introspection.GetDDVersionReturnsDeprecatedSentinel` | covered |

### Version sentinel

The tripwire: the core stores `ids_properties/version_put/data_dictionary` as
opaque data and interprets no DD version. A current-behavior test any future
version-negotiation work will watch.

| Capability | Source | Unit | Integ. | Test(s) | Status |
|---|---|:--:|:--:|---|---|
| `version_put/data_dictionary` round-trips verbatim; writing it does **not** change `getDDVersion()` | CLAUDE.md; `al_defs.h.in` | ✓ (Memory) | ✓ (HDF5) | `Backends/VersionSentinel.VersionPutRoundTripsOpaquelyAndIsNotInterpreted` | covered |

---

# Part 2 — Backend implementer audience

Exercised **through the C ABI** (the suite does not link the C++ `Backend`
classes), so these mirror Part 1 rows from the storage layer's side. Where a
Part-1 op above already drives the backend method, this is "covered (indirect)"
and points at the same test.

| Cluster / Capability | Source | Unit | Integ. | Test(s) — and residual | Status |
|---|---|:--:|:--:|---|---|
| **A** `initBackend` factory selects the backend from the URI | `Backend::initBackend` | ✓ (Memory) | ✓ (HDF5, ASCII) | every always-on backend instantiated via `build_uri` in `RoundTripMatrix`. Residual: the unrecognized-ID throw path in `Backend::initBackend` is straightforward by inspection (a plain `else` throwing `ALBackendException`) but untested — low-value relative to the rest of this row, left as a residual rather than a separate row | covered (indirect) |
| **B** `getVersion` (installed vs stored, drift check) | `al_backend.h` | — | — | Reachable in principle: `al_begin_dataentry_action`/`al_plugin_begin_global_action`/`al_plugin_begin_slice_action` all compare `backend->getVersion(NULL)` (compiled) against `backend->getVersion(pctx)` (stored) on open/write and throw `LOWLEVEL_ERR` on a mismatch. Forcing the mismatch needs writing a pulse then overwriting its on-disk HDF5 backend-version attribute directly via the HDF5 C API — out of this suite's scope (no HDF5 include/link wiring in the test target). **Terminal gap**, not deferred to a future step: reachable via the C ABI, but pinning it needs infrastructure this suite does not have | gap |
| **B** `openPulse` / `closePulse` | `al_backend.h` | ✓ (Memory) | ✓ (HDF5, ASCII) | via `al_begin_dataentry_action` / `al_close_pulse` in all suites | covered (indirect) |
| **C** `beginAction` / `endAction` | `al_backend.h` | ✓ (Memory) | ✓ (HDF5, ASCII) | via `al_begin_global_action` / `al_end_action` | covered (indirect) |
| **C** `writeData` / `readData` (0=not-found vs 1=success inner convention) | `al_backend.h` | ✓ (Memory) | ✓ (HDF5, ASCII) | via `al_write_data` / `al_read_data` — `RoundTripMatrix` (+ the CHAR-scalar / ASCII-maxdim xfails above) | covered |
| **C** `deleteData` | `al_backend.h` | ✓ (Memory) | ✓ (HDF5) | via `al_delete_data` — see Cluster 2 row above and its three xfail rows | covered (indirect) |
| **C** `beginArraystructAction` | `al_backend.h` | ✓ (Memory) | ✓ (HDF5) | via `al_begin_arraystruct_action` — see Cluster 2 row above | covered (indirect) |
| **D** `get_occurrences` | `al_backend.h` | — | ✓ | via `al_get_occurrences` — `Occurrences.*` | covered (indirect) |
| **D** `list_filled_paths` (per-backend: HDF5 real, others throw) | `al_backend.h` | ✓ (Memory) | ✓ (HDF5) | via `al_list_filled_paths` — `CapabilityMatrix.ListFilledPathsPositiveOrRefused` pins both the HDF5 impl and the unconditional throw on Memory·ASCII·Flexbuffers | covered |
| **E** `supportsTimeDataInterpolation` / `supportsTimeRangeOperation` | `al_backend.h` | ✓ (Memory) | ✓ (HDF5) | asserted through their sole ABI consequence (op accepted vs refused per backend): `CapabilityMatrix.{TimeRange,Slice,SliceWriteBegin}*`. The empirically-established fact that **Memory supports slice** (contrary to a common assumption) is encoded here | covered (indirect) |
| **E** `initDataInterpolationComponent` (framework-driven) | `Backend::create` | — | — | Confirmed unconditionally invoked from `Backend::create()` for any backend that supports slice or timerange, i.e. on every relevant `al_begin_dataentry_action` already exercised elsewhere in this suite — but it has no side effect distinguishable through the C ABI beyond enabling the slice/timerange machinery `Hdf5TimeDependent.*`/`CapabilityMatrix.*` already cover. **Terminal gap**: genuinely not separately ABI-observable, not merely untested | gap |

---

# Part 3 — Plugin author audience

The plugin-author side of the plugin interface, one row per feature.

| Cluster / Capability | Source | Unit | Integ. | Test(s) | Status |
|---|---|:--:|:--:|---|---|
| **1** Provenance metadata (`getName`/`getVersion`/`getCommit`/…) | `provenance_plugin_feature.h` | ✓ | — | Read back from stored metadata: `PluginTest.WritePluginsMetadataStoresBoundPluginProvenance` asserts `name`/`version`/`commit`/`repository` match `ContractTestPlugin`'s provenance; `ReadbackPlugins.*` additionally exercises `getReadbackVersion` being checked for self-consistency against `getVersion` | covered |
| **2** Parameter configuration (`setParameter` / `setParameters`) | `access_layer_base_plugin.h` | ✓ | — | `setParameter` is reached (with the exact value) via `al_setvalue_*` on the registered fixture plugin: `PluginTest.SetValue{IntScalar,DoubleScalar}OnRegisteredPluginReachesPlugin` (asserted through the plugin's parameter log). The User-side unregistered-name crash is xfail'd in Part 1 Cluster 3. `setParameters` (bulk) has no C-ABI seam of its own (only the single-parameter `al_setvalue_*` functions exist) — it is invoked internally as part of `al_bind_readback_plugins` (`ReadbackPlugins.*` exercises the call, with an empty `parameters` string) but a caller cannot address it directly, so a residual "test bulk setParameters directly" is not achievable through the C ABI. **Terminal gap** for the direct-call residual, not deferred | covered (indirect) |
| **3** Action lifecycle & data interception (`begin_*_action`, `read_data`/`write_data`, `node_operation`) | `access_layer_plugin.h` | ✓ | — | `al_write_data`/`al_read_data` check `LLplugin::getBoundPlugins` before touching the backend: `PluginTest.BoundPluginInterceptsWriteInsteadOfBackend` proves a bound plugin's inert `write_data()` absorbs a write (the value never reaches the Memory backend, contrasted with an unbound sibling field that round-trips normally); `PluginTest.BoundPluginInterceptsReadInsteadOfBackend` proves the symmetric case for `read_data()`. `node_operation`'s PUT/GET classification is exercised as an asserted dependency of `findPutOperationPlugins`/`findGetOperationPlugins` in the `WritePluginsMetadata`/`ReadbackPlugins` tests. `begin_*_action` hooks on a *regular* bound plugin remain inert-only (`ContractTestPlugin`'s are no-ops) — no test drives a plugin that does real work in them, since none of the existing behaviors need one | covered (indirect) |
| **4** Readback metadata (`getReadback*`) | `readback_plugin_feature.h` | ✓ | — | `ReadbackPlugins.BindReadbackPluginsAutoRegistersAndBindsFromStoredMetadata` — `test_plugin_fixture.cpp`'s `ContractTestPlugin` extended with `AL_CONTRACT_PLUGIN_READBACK_PATH` to opt a single path into readback capability, self-consistent with its own provenance (so the version-match check in `bind_readback_plugins` passes) | covered |
| **5** Low-level reentry (`al_plugin_*`); `al_plugin_begin_timerange_action` is broken (declaration/definition mismatch) | `al_lowlevel.h` (`al_plugin_*`) | ✓ | — | `PluginReentry.{WriteDataReentersTheBackendDirectly,ReadDataAlsoReentersTheBackendDirectly}` call `al_plugin_begin_global_action`/`al_plugin_write_data`/`al_plugin_read_data`/`al_plugin_end_action` directly (no plugin object needed — they bypass dispatch straight to the backend) and cross-check against the ordinary `al_write_data`/`al_read_data` path. `al_plugin_begin_timerange_action` is excluded — the reentry bug is tracked separately as an upstream GitHub issue, not re-characterized here | covered |

---

## xfail bookkeeping — every xfail now has a paired tripwire

The discipline is "correct-contract `DISABLED_` test **plus** a paired
current-behavior tripwire, so the xfail can't rot." All twenty xfail rows
satisfy it — a fix to any underlying defect turns its tripwire red, forcing
whoever fixed it to enable the paired `DISABLED_` correct-contract test:

| Defect | Correct-contract (`DISABLED_`) | Current-behavior tripwire |
|---|---|---|
| HDF5 CHAR scalar crashes | `RoundTripKnownDefects.DISABLED_Hdf5CharScalarRoundTrips` | `RoundTripKnownDefectsDeath.Hdf5CharScalarCurrentlyCrashes` |
| ASCII rank-7 INTEGER aborts | `…DISABLED_AsciiIntegerMaxdimRoundTrips` | `RoundTripKnownDefectsDeath.AsciiIntegerMaxdimCurrentlyAborts` |
| ASCII rank-7 DOUBLE corrupts (or crashes) | `…DISABLED_AsciiDoubleMaxdimRoundTrips` | `RoundTripKnownDefectsDeath.AsciiDoubleMaxdimCurrentlyCorrupts` |
| ASCII rank-7 COMPLEX corrupts (or crashes) | `…DISABLED_AsciiComplexMaxdimRoundTrips` | `RoundTripKnownDefectsDeath.AsciiComplexMaxdimCurrentlyCorrupts` |
| `build_uri` can't address FLEXBUFFERS | `…DISABLED_BuildUriSupportsFlexbuffers` | `RoundTripKnownDefects.BuildUriFlexbuffersCurrentlyFails` |
| slice append doesn't accumulate | `Hdf5SliceAppend.DISABLED_AppendedSlicesAllPersist` | `Hdf5SliceAppend.OnlyLastAppendedSlicePersists_CurrentBehavior` |
| plugin setvalue (int) unregistered-name crash | `KnownDefects.DISABLED_SetValueIntScalarUnregisteredPluginReturnsError` | `KnownDefectsDeath.SetValueIntScalarUnregisteredPluginCurrentlyCrashes` |
| plugin setvalue (double) unregistered-name crash | `KnownDefects.DISABLED_SetValueDoubleScalarUnregisteredPluginReturnsError` | `KnownDefectsDeath.SetValueDoubleScalarUnregisteredPluginCurrentlyCrashes` |
| plugin setvalue (generic) unregistered-name crash | `KnownDefects.DISABLED_SetValueGenericUnregisteredPluginReturnsError` | `KnownDefectsDeath.SetValueGenericUnregisteredPluginCurrentlyCrashes` |
| unregister leaves a never-bound plugin registered | `PluginTest.DISABLED_UnregisterNeverBoundPluginDestroysIt` | `PluginTest.UnregisterNeverBoundPluginLeavesItRegistered_CurrentBehavior` |
| `register` swallows the dlopen failure (NDEBUG-stripped assert) | `PluginTest.DISABLED_RegisterUnloadableSharedLibReportsDlopenFailure` | `PluginTest.RegisterUnloadableSharedLibSwallowsAssert_CurrentBehavior` |
| ASCII `CREATE_PULSE` overwrites instead of refusing | `ModeKnownDefects.DISABLED_AsciiCreatePulseFailsWhenAlreadyExists` | `ModeKnownDefects.AsciiCreatePulseCurrentlyOverwritesSilently` |
| `ERASE_PULSE` == `CLOSE_PULSE` on HDF5 | `ErasePulseKnownDefects.DISABLED_Hdf5EraseMakesPulseUnopenable` | `ErasePulseKnownDefects.Hdf5EraseCurrentlyLeavesPulseOpenable` |
| `ERASE_PULSE` == `CLOSE_PULSE` on ASCII | `…DISABLED_AsciiEraseMakesPulseUnopenable` | `ErasePulseKnownDefects.AsciiEraseCurrentlyLeavesPulseOpenable` |
| `ERASE_PULSE` == `CLOSE_PULSE` on Memory | `…DISABLED_MemoryEraseMakesPulseUnopenable` | `ErasePulseKnownDefects.MemoryEraseCurrentlyLeavesPulseOpenable` |
| `al_get_backendID` accepts a non-pulse context via unchecked `static_cast` | `GetBackendIdKnownDefects.DISABLED_WrongContextTypeReturnsError` | `GetBackendIdKnownDefects.WrongContextTypeCurrentlySucceedsViaUnsafeCast` |
| ASCII AOS read always reports size 0 | `AosKnownDefects.DISABLED_AsciiAosReadReportsWrittenSize` | `AosKnownDefects.AsciiAosReadCurrentlyReportsZero` |
| HDF5 leaf/structure delete wipes the whole occurrence | `DeleteKnownDefects.DISABLED_Hdf5LeafDeleteLeavesSiblingIntact` | `DeleteKnownDefects.Hdf5LeafDeleteCurrentlyWipesWholeOccurrence` |
| Memory root delete is a no-op | `DeleteKnownDefects.DISABLED_MemoryRootDeleteClearsWholeIds` | `DeleteKnownDefects.MemoryRootDeleteCurrentlyDoesNothing` |
| ASCII delete is a no-op at every granularity | `DeleteKnownDefects.DISABLED_AsciiDeleteRemovesLeaf` | `DeleteKnownDefects.AsciiDeleteIsCurrentlyANoOp` |
