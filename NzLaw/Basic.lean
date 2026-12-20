/-!
# NzLaw.Basic

Core types for structural checks of New Zealand legislation.

Modelled on `CaLaw.Basic` in richardsondx/lean-canadian-law (MIT): each
reference carries a hint to where its target sits, and the kernel checks
the hint with one lookup and one comparison. This library keeps the hint
as a hint only: when the row at the hint does not carry the target, the
lookup searches every row, so `absent` is proved, not assumed
(`resolveProv_absent`).

An instrument's reference targets (`Instr.provs`) are stored in chunks of
at most a fixed size, and a hint is a pair (chunk, offset). A lookup walks
at most the number of chunks plus the chunk size, not the length of the
instrument (review N27). References are also stored in chunks, and the
generated modules prove one agreement theorem per reference chunk, so no
single kernel check covers a whole large Act. `intWith_eq_claimed` and its
external twin turn the chunk theorems into whole-instrument fault lists
without evaluating the lookups again.

An external reference names the loaded instrument that holds its target
(found by id) as a Lean constant, so its claims are checked against that
instrument's own data, not against a copy of a corpus index (review N28).
A reference whose id no loaded instrument carries is not a Lean claim:
the report lists it as unverified.

New Zealand provision labels are alphanumeric (`5A`, `12(1)(a)(ii)`), so a
provision's identity is its context (`body` or `sch1`), its label path,
and its PCO id. Three fault lists fall out of the lookups: dangling
references (`absent`), references to repealed or revoked provisions
(`repealed`) and references to expired or spent ones (`expired`). A
repealed instrument is a separate external fault.

These are structural checks of text. They are not legal advice, and this
library is not an official version of any legislation.
-/

namespace NzLaw

/-- Whether a provision is in force, repealed or revoked, expired or
    spent, or not yet in force. Expired is kept apart from repealed. -/
inductive ProvStatus where
  | live
  | repealed
  | expired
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
    `repealed` is a reference whose target exists and is repealed or
    revoked; `expired` one whose target exists and is expired or spent.
    `notInForce` is carried so a not-in-force target is not reported
    as dangling, repealed or expired. -/
inductive TargetStatus where
  | live
  | repealed
  | expired
  | absent
  | notInForce
  deriving DecidableEq, Repr

/-- One reference target: a structural element of the instrument that
    carries a PCO id and sits in host text (a section, Part, subpart,
    schedule, heading, crosshead, form, preamble, amendment-schedule group
    or definition). `path` is the label path inside `ctx`, for example
    `["12", "1", "a", "ii"]`. `id` is the PCO id. -/
structure Prov where
  ctx : String
  path : List String
  label : String
  id : String
  status : ProvStatus
  lang : String
  deriving Repr

/-- One instrument's structure. `provs` holds its reference targets in
    document order, in chunks. Only host targets are stored: a provision
    inside amending text, a quotation or a history note is not a target
    of anything in this instrument. -/
structure Instr where
  id : String
  title : String
  kind : String
  status : InstrStatus
  provs : List (List Prov)
  defs : List String
  deriving Repr

/-- Internal reference. `(chunk, offset)` is a hint into `Instr.provs`.
    `target` is the PCO id. `status` is the generator's claim; the kernel
    recomputes it with `resolveProv`. -/
structure IntRef where
  site : String
  target : String
  chunk : Nat
  offset : Nat
  status : TargetStatus
  deriving DecidableEq, Repr

/-- External reference into the loaded instrument `instr`, which the
    generator found by the target's id. `(chunk, offset)` is a hint into
    `instr.provs`. Both statuses are claims; the kernel recomputes them
    from `instr` itself. -/
structure ExtRef where
  site : String
  instr : Instr
  target : String
  chunk : Nat
  offset : Nat
  instrStatus : TargetStatus
  provStatus : TargetStatus
  deriving Repr

def provStatusOf : ProvStatus → TargetStatus
  | .live => .live
  | .repealed => .repealed
  | .expired => .expired
  | .notInForce => .notInForce

def instrStatusOf : InstrStatus → TargetStatus
  | .inForce => .live
  | .repealed => .repealed
  | .notInForce => .notInForce

/-! ### Lookups

The hint is only a hint. If the row at `(chunk, offset)` does not carry
the target id, every row of every chunk is searched. So a wrong or
out-of-range hint can never make a target that exists look `absent`:
`absent` is returned only when no row carries the id
(`resolveProv_absent`). An empty target names nothing and is always
`absent`. The search costs a full pass, but only for references whose hint
misses, which for a correct generator are exactly the absent ones. -/

/-- Search every chunk for a row with id `target`. -/
def searchProv (provs : List (List Prov)) (target : String) : TargetStatus :=
  if target == "" then .absent else
  match provs.flatten.find? (fun p => p.id == target) with
  | some p => provStatusOf p.status
  | none => .absent

/-- The row at a hint, if there is one. -/
def atHint (provs : List (List Prov)) (chunk offset : Nat) : Option Prov :=
  match provs[chunk]? with
  | some rows => rows[offset]?
  | none => none

/-- Look a target id up, using `(chunk, offset)` as a hint. A miss at the
    hint falls back to `searchProv`. -/
def resolveProv (provs : List (List Prov)) (chunk offset : Nat) (target : String) : TargetStatus :=
  if target == "" then .absent else
  match atHint provs chunk offset with
  | some p => if p.id == target then provStatusOf p.status else searchProv provs target
  | none => searchProv provs target

theorem provStatusOf_ne_absent (s : ProvStatus) : provStatusOf s ≠ .absent := by
  cases s <;> decide

theorem instrStatusOf_ne_absent (s : InstrStatus) : instrStatusOf s ≠ .absent := by
  cases s <;> decide

/-- Soundness of `absent`: whatever the hint, if the lookup says `absent`
    then no row of any chunk carries the target id. -/
theorem resolveProv_absent {provs : List (List Prov)} {chunk offset : Nat} {target : String}
    (h : resolveProv provs chunk offset target = .absent) :
    ∀ rows ∈ provs, ∀ p ∈ rows, p.id ≠ target ∨ target = "" := by
  intro rows hrows p hp
  by_cases he : target = ""
  · exact Or.inr he
  · refine Or.inl ?_
    have hs : searchProv provs target = .absent := by
      unfold resolveProv at h
      simp only [he, beq_iff_eq, if_false] at h
      split at h
      · split at h
        · exact absurd h (provStatusOf_ne_absent _)
        · exact h
      · exact h
    unfold searchProv at hs
    simp only [he, beq_iff_eq, if_false] at hs
    split at hs
    · exact absurd hs (provStatusOf_ne_absent _)
    · rename_i hn
      have := List.find?_eq_none.mp hn p (List.mem_flatten.mpr ⟨rows, hrows, hp⟩)
      simpa using this

/-- `filterMap` only looks at the members of the list. -/
theorem filterMap_congr_mem {α β : Type} {f g : α → Option β} :
    ∀ (l : List α), (∀ x ∈ l, f x = g x) → l.filterMap f = l.filterMap g
  | [], _ => rfl
  | a :: l, h => by
    have ha : f a = g a := h a (by simp)
    have hl := filterMap_congr_mem l (fun x hx => h x (by simp [hx]))
    simp only [List.filterMap_cons, ha, hl]

/-! ### Internal references -/

def intResolved (provs : List (List Prov)) (r : IntRef) : TargetStatus :=
  resolveProv provs r.chunk r.offset r.target

/-- Every claim in one chunk of references matches the lookup. -/
def intChunkAgrees (provs : List (List Prov)) (refs : List IntRef) : Bool :=
  refs.all fun r => intResolved provs r == r.status

/-- Every claim in every chunk matches the lookup. -/
def intAgrees (provs : List (List Prov)) (chunks : List (List IntRef)) : Bool :=
  chunks.all (intChunkAgrees provs)

/-- References whose target the lookup finds with status `s`, as
    `(site, target id)`. -/
def intWith (provs : List (List Prov)) (s : TargetStatus) (chunks : List (List IntRef)) :
    List (String × String) :=
  chunks.flatMap fun refs =>
    refs.filterMap fun r => if intResolved provs r == s then some (r.site, r.target) else none

/-- References the generator claims have status `s`. No lookup. -/
def intClaimed (s : TargetStatus) (chunks : List (List IntRef)) : List (String × String) :=
  chunks.flatMap fun refs =>
    refs.filterMap fun r => if r.status == s then some (r.site, r.target) else none

/-- Once every claim agrees with the lookup, the fault lists are the
    claimed lists. -/
theorem intWith_eq_claimed {provs : List (List Prov)} {chunks : List (List IntRef)}
    (h : intAgrees provs chunks = true) (s : TargetStatus) :
    intWith provs s chunks = intClaimed s chunks := by
  induction chunks with
  | nil => rfl
  | cons refs rest ih =>
    simp only [intAgrees, List.all_cons, Bool.and_eq_true] at h
    obtain ⟨h1, h2⟩ := h
    simp only [intWith, intClaimed, List.flatMap_cons] at ih ⊢
    rw [ih h2]
    congr 1
    apply filterMap_congr_mem
    intro r hr
    have hr' := List.all_eq_true.mp h1 r hr
    simp only [beq_iff_eq] at hr'
    simp only [hr']

/-! ### External references -/

def extInstrResolved (r : ExtRef) : TargetStatus :=
  instrStatusOf r.instr.status

def extProvResolved (r : ExtRef) : TargetStatus :=
  resolveProv r.instr.provs r.chunk r.offset r.target

/-- Every claim in one chunk of external references matches the target
    instrument's own data. -/
def extChunkAgrees (refs : List ExtRef) : Bool :=
  refs.all fun r => extInstrResolved r == r.instrStatus && extProvResolved r == r.provStatus

def extAgrees (chunks : List (List ExtRef)) : Bool :=
  chunks.all extChunkAgrees

/-- External references whose target the lookup finds with status `s`, as
    `(site, instrument id ++ "#" ++ target id)`. -/
def extProvWith (s : TargetStatus) (chunks : List (List ExtRef)) : List (String × String) :=
  chunks.flatMap fun refs =>
    refs.filterMap fun r =>
      if extProvResolved r == s then some (r.site, r.instr.id ++ "#" ++ r.target) else none

def extProvClaimed (s : TargetStatus) (chunks : List (List ExtRef)) : List (String × String) :=
  chunks.flatMap fun refs =>
    refs.filterMap fun r =>
      if r.provStatus == s then some (r.site, r.instr.id ++ "#" ++ r.target) else none

/-- External references whose target instrument has status `s`. -/
def extInstrWith (s : TargetStatus) (chunks : List (List ExtRef)) : List (String × String) :=
  chunks.flatMap fun refs =>
    refs.filterMap fun r => if extInstrResolved r == s then some (r.site, r.instr.id) else none

def extInstrClaimed (s : TargetStatus) (chunks : List (List ExtRef)) : List (String × String) :=
  chunks.flatMap fun refs =>
    refs.filterMap fun r => if r.instrStatus == s then some (r.site, r.instr.id) else none

theorem extProvWith_eq_claimed {chunks : List (List ExtRef)}
    (h : extAgrees chunks = true) (s : TargetStatus) :
    extProvWith s chunks = extProvClaimed s chunks := by
  induction chunks with
  | nil => rfl
  | cons refs rest ih =>
    simp only [extAgrees, List.all_cons, Bool.and_eq_true] at h
    obtain ⟨h1, h2⟩ := h
    simp only [extProvWith, extProvClaimed, List.flatMap_cons] at ih ⊢
    rw [ih h2]
    congr 1
    apply filterMap_congr_mem
    intro r hr
    have hr' := List.all_eq_true.mp h1 r hr
    simp only [Bool.and_eq_true, beq_iff_eq] at hr'
    simp only [hr'.2]

theorem extInstrWith_eq_claimed {chunks : List (List ExtRef)}
    (h : extAgrees chunks = true) (s : TargetStatus) :
    extInstrWith s chunks = extInstrClaimed s chunks := by
  induction chunks with
  | nil => rfl
  | cons refs rest ih =>
    simp only [extAgrees, List.all_cons, Bool.and_eq_true] at h
    obtain ⟨h1, h2⟩ := h
    simp only [extInstrWith, extInstrClaimed, List.flatMap_cons] at ih ⊢
    rw [ih h2]
    congr 1
    apply filterMap_congr_mem
    intro r hr
    have hr' := List.all_eq_true.mp h1 r hr
    simp only [Bool.and_eq_true, beq_iff_eq] at hr'
    simp only [hr'.1]

/-! A hand-written sample, independent of the generator, so the fault
    functions are kernel-checked even before any fixture is emitted. -/

def sampleOther : Instr where
  id := "OTHER"
  title := "Other sample"
  kind := "act"
  status := .inForce
  provs := [[Prov.mk "body" ["1"] "1" "P" .live "en-NZ"],
            [Prov.mk "body" ["2"] "2" "R" .repealed "en-NZ"]]
  defs := []

def sampleOld : Instr where
  id := "OLD"
  title := "Repealed sample"
  kind := "act"
  status := .repealed
  provs := [[Prov.mk "body" ["1"] "1" "Q" .live "en-NZ"]]
  defs := []

def kernelSample : Instr where
  id := "sample"
  title := "Kernel sample"
  kind := "act"
  status := .inForce
  provs := [[Prov.mk "body" ["1"] "1" "A" .live "en-NZ"],
            [Prov.mk "body" ["2"] "2" "B" .repealed "en-NZ"]]
  defs := []

def kernelSampleInts : List (List IntRef) := [
  [IntRef.mk "body:1" "B" 1 0 .repealed],
  [IntRef.mk "body:1" "Z" 2 0 .absent]
]

def kernelSampleExts : List (List ExtRef) := [
  [ExtRef.mk "body:1" sampleOther "P" 0 0 .live .live,
   ExtRef.mk "body:1" sampleOther "R" 1 0 .live .repealed,
   ExtRef.mk "body:1" sampleOther "Z" 2 0 .live .absent,
   ExtRef.mk "body:1" sampleOld "Q" 0 0 .repealed .live]
]

theorem kernelSample_int_agrees : intAgrees kernelSample.provs kernelSampleInts = true := by
  decide

theorem kernelSample_int_dangling :
    intWith kernelSample.provs .absent kernelSampleInts = [("body:1", "Z")] := by
  rw [intWith_eq_claimed kernelSample_int_agrees]
  decide

theorem kernelSample_int_repealed :
    intWith kernelSample.provs .repealed kernelSampleInts = [("body:1", "B")] := by
  decide

theorem kernelSample_ext_agrees : extAgrees kernelSampleExts = true := by
  decide

theorem kernelSample_ext_dangling :
    extProvWith .absent kernelSampleExts = [("body:1", "OTHER#Z")] := by
  rw [extProvWith_eq_claimed kernelSample_ext_agrees]
  decide

theorem kernelSample_ext_repealed :
    extProvWith .repealed kernelSampleExts = [("body:1", "OTHER#R")] := by
  decide

theorem kernelSample_ext_repealed_instr :
    extInstrWith .repealed kernelSampleExts = [("body:1", "OLD")] := by
  decide

/-! Regression for the audit probe (AUDIT-1, A7). Provision `S1` exists at
    the first row, but the claim says it is absent, at an out-of-range
    hint. Before the hint-and-search lookup the kernel accepted the false
    dangling claim. Now the claim is rejected and the reference resolves
    as live. -/

def auditProbe : Instr where
  id := "P"
  title := "Audit probe"
  kind := "act"
  status := .inForce
  provs := [[Prov.mk "body" ["1"] "1" "S1" .live "en-NZ"]]
  defs := []

def auditProbeInts : List (List IntRef) := [[IntRef.mk "body:2" "S1" 99 7 .absent]]

def auditProbeExts : List (List ExtRef) := [[ExtRef.mk "body:2" sampleOther "P" 7 9 .live .absent]]

theorem auditProbe_false_absent_claim_rejected :
    intAgrees auditProbe.provs auditProbeInts = false := by
  decide

theorem auditProbe_not_dangling : intWith auditProbe.provs .absent auditProbeInts = [] := by
  decide

theorem auditProbe_ext_false_absent_claim_rejected : extAgrees auditProbeExts = false := by
  decide

theorem auditProbe_ext_not_dangling : extProvWith .absent auditProbeExts = [] := by
  decide

end NzLaw
