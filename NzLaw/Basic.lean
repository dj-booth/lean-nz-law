/-!
# NzLaw.Basic

Core types for structural checks of New Zealand legislation.

Modelled on `CaLaw.Basic` in richardsondx/lean-canadian-law (MIT):
each reference carries the index of its target in the list it must
resolve in, and the kernel checks that index with one list lookup
and one comparison. A scan of the whole list per reference ran out
of memory on the largest Canadian instruments, so the position is
the scaling device. This skeleton keeps it.

New Zealand provision labels are alphanumeric (`5A`, `12(1)(a)(ii)`),
so a provision's identity is its context (`body` or `sch1`), its
label path, and its PCO id. A reference also carries a resolved
status. The kernel recomputes that status from the list. Two fault
lists fall out: dangling references (`absent`) and references to a
repealed or revoked provision (`repealed`). A repealed instrument is
a separate external fault.

These are structural checks of text. They are not legal advice, and
this library is not an official version of any legislation.
-/

namespace NzLaw

/-- Whether a provision is in force, repealed/revoked/expired/spent,
    or not yet in force. -/
inductive ProvStatus where
  | live
  | repealed
  | notInForce
  deriving DecidableEq, Repr

/-- Whether an instrument is in force, repealed/expired/spent, or
    not in force. -/
inductive InstrStatus where
  | inForce
  | repealed
  | notInForce
  deriving DecidableEq, Repr

/-- What a lookup actually found.
    `absent` is a dangling reference.
    `repealed` is a reference whose target exists and is repealed,
    revoked, expired, or spent.
    `notInForce` is carried so a not-in-force target is not reported
    as dangling or repealed. -/
inductive TargetStatus where
  | live
  | repealed
  | absent
  | notInForce
  deriving DecidableEq, Repr

/-- One labelled provision node: a section/clause (`prov`), a
    subsection (`subprov`), or a paragraph (`label-para`).
    `path` is the label path inside `ctx`, for example
    `["12", "1", "a", "ii"]`. `id` is the PCO id. -/
structure Prov where
  ctx : String
  path : List String
  label : String
  id : String
  status : ProvStatus
  lang : String
  deriving Repr

/-- Internal reference. `position` indexes `Instr.provs`. `target` is
    the PCO id that must sit at that index. `status` is the
    generator's claim; `intResolved` recomputes it. -/
structure IntRef where
  site : String
  target : String
  position : Nat
  status : TargetStatus
  deriving DecidableEq, Repr

/-- External reference.
    `instrPos` indexes the corpus instrument list.
    `provPos` indexes the flat corpus provision list, whose keys are
    `instrumentId ++ "#" ++ provisionId`.
    Both statuses are claims. The kernel recomputes them. -/
structure ExtRef where
  site : String
  instrTarget : String
  instrPos : Nat
  provTarget : String
  provPos : Nat
  instrStatus : TargetStatus
  provStatus : TargetStatus
  deriving DecidableEq, Repr

/-- One instrument as structural data. Only host provisions and host
    operative references are stored. Text inside amending blocks,
    quotations, amendment schedules, history notes, examples, and
    footnotes is left out, so those references are not charged to
    this instrument. -/
structure Instr where
  id : String
  title : String
  kind : String
  status : InstrStatus
  provs : List Prov
  defs : List String
  intRefs : List IntRef
  extRefs : List ExtRef
  deriving Repr

/-- One row of the corpus instrument index. -/
structure InstrRow where
  id : String
  status : InstrStatus
  deriving Repr

/-- One row of the flat corpus provision index.
    `key` is `instrId ++ "#" ++ provId`. -/
structure ProvRow where
  instrId : String
  key : String
  status : ProvStatus
  deriving Repr

def provStatusOf : ProvStatus → TargetStatus
  | .live => .live
  | .repealed => .repealed
  | .notInForce => .notInForce

def instrStatusOf : InstrStatus → TargetStatus
  | .inForce => .live
  | .repealed => .repealed
  | .notInForce => .notInForce

/-- Look a provision id up at `position`. Out of range, or a different
    id at that index, is `absent`. -/
def resolveProv (provs : List Prov) (position : Nat) (target : String) : TargetStatus :=
  match provs[position]? with
  | none => .absent
  | some p => if p.id == target then provStatusOf p.status else .absent

/-- Look an instrument id up at `position`. -/
def resolveInstr (rows : List InstrRow) (position : Nat) (target : String) : TargetStatus :=
  match rows[position]? with
  | none => .absent
  | some r => if r.id == target then instrStatusOf r.status else .absent

/-- Look a corpus provision key up at `position`. -/
def resolveProvRow (rows : List ProvRow) (position : Nat) (target : String) : TargetStatus :=
  match rows[position]? with
  | none => .absent
  | some r => if r.key == target then provStatusOf r.status else .absent

def intResolved (i : Instr) (r : IntRef) : TargetStatus :=
  resolveProv i.provs r.position r.target

def extInstrResolved (rows : List InstrRow) (r : ExtRef) : TargetStatus :=
  resolveInstr rows r.instrPos r.instrTarget

def extProvResolved (rows : List ProvRow) (r : ExtRef) : TargetStatus :=
  resolveProvRow rows r.provPos r.provTarget

/-- The generator's internal-status claims match the lookup. -/
def intStatusAgrees (i : Instr) : Bool :=
  i.intRefs.all fun r => intResolved i r == r.status

/-- The generator's external-status claims match the lookup. -/
def extStatusAgrees (instrRows : List InstrRow) (provRows : List ProvRow) (i : Instr) : Bool :=
  i.extRefs.all fun r =>
    extInstrResolved instrRows r == r.instrStatus &&
      extProvResolved provRows r == r.provStatus

/-- Internal references whose target is not in this instrument. -/
def intDangling (i : Instr) : List (String × String) :=
  i.intRefs.filterMap fun r =>
    if intResolved i r == .absent then some (r.site, r.target) else none

/-- Internal references whose target provision is repealed, revoked,
    expired, or spent. -/
def intRepealed (i : Instr) : List (String × String) :=
  i.intRefs.filterMap fun r =>
    if intResolved i r == .repealed then some (r.site, r.target) else none

/-- External references whose target instrument is not in the corpus. -/
def extDanglingInstr (rows : List InstrRow) (i : Instr) : List (String × String) :=
  i.extRefs.filterMap fun r =>
    if extInstrResolved rows r == .absent then some (r.site, r.instrTarget) else none

/-- External references whose target provision is not in the corpus. -/
def extDanglingProv (rows : List ProvRow) (i : Instr) : List (String × String) :=
  i.extRefs.filterMap fun r =>
    if extProvResolved rows r == .absent then some (r.site, r.provTarget) else none

/-- External references whose target provision is repealed, revoked,
    expired, or spent. -/
def extRepealedProv (rows : List ProvRow) (i : Instr) : List (String × String) :=
  i.extRefs.filterMap fun r =>
    if extProvResolved rows r == .repealed then some (r.site, r.provTarget) else none

/-- External references whose target instrument is repealed, expired,
    or spent. A live provision inside a repealed instrument is still
    a fault here. -/
def extRepealedInstr (rows : List InstrRow) (i : Instr) : List (String × String) :=
  i.extRefs.filterMap fun r =>
    if extInstrResolved rows r == .repealed then some (r.site, r.instrTarget) else none

/-! A hand-written sample, independent of the generator, so the fault
    functions are kernel-checked even before any fixture is emitted. -/

def kernelSample : Instr where
  id := "sample"
  title := "Kernel sample"
  kind := "act"
  status := .inForce
  provs := [
    Prov.mk "body" ["1"] "1" "A" .live "en-NZ",
    Prov.mk "body" ["2"] "2" "B" .repealed "en-NZ"
  ]
  defs := []
  intRefs := [
    IntRef.mk "body:1" "B" 1 .repealed,
    IntRef.mk "body:1" "Z" 2 .absent
  ]
  extRefs := [
    ExtRef.mk "body:1" "OTHER" 0 "OTHER#P" 0 .live .live,
    ExtRef.mk "body:1" "OTHER" 0 "OTHER#R" 1 .live .repealed,
    ExtRef.mk "body:1" "OTHER" 0 "OTHER#Z" 3 .live .absent,
    ExtRef.mk "body:1" "OLD" 1 "OLD#Q" 2 .repealed .live,
    ExtRef.mk "body:1" "GONE" 2 "GONE#Z" 3 .absent .absent
  ]

def kernelSampleInstrRows : List InstrRow := [
  InstrRow.mk "OTHER" .inForce,
  InstrRow.mk "OLD" .repealed
]

def kernelSampleProvRows : List ProvRow := [
  ProvRow.mk "OTHER" "OTHER#P" .live,
  ProvRow.mk "OTHER" "OTHER#R" .repealed,
  ProvRow.mk "OLD" "OLD#Q" .live
]

theorem kernelSample_int_status : intStatusAgrees kernelSample = true := by
  decide

theorem kernelSample_int_dangling :
    intDangling kernelSample = [("body:1", "Z")] := by
  decide

theorem kernelSample_int_repealed :
    intRepealed kernelSample = [("body:1", "B")] := by
  decide

theorem kernelSample_ext_status :
    extStatusAgrees kernelSampleInstrRows kernelSampleProvRows kernelSample = true := by
  decide

theorem kernelSample_ext_dangling_instr :
    extDanglingInstr kernelSampleInstrRows kernelSample = [("body:1", "GONE")] := by
  decide

theorem kernelSample_ext_dangling_prov :
    extDanglingProv kernelSampleProvRows kernelSample =
      [("body:1", "OTHER#Z"), ("body:1", "GONE#Z")] := by
  decide

theorem kernelSample_ext_repealed_prov :
    extRepealedProv kernelSampleProvRows kernelSample = [("body:1", "OTHER#R")] := by
  decide

theorem kernelSample_ext_repealed_instr :
    extRepealedInstr kernelSampleInstrRows kernelSample = [("body:1", "OLD")] := by
  decide

end NzLaw
