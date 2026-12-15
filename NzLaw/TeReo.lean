/-
Te reo parity: do a Māori run and its English run carry the same labels?

Structural checks of published text. Not legal advice. Not an official
version of New Zealand legislation. Labels are compared, never the text:
Māori and English texts may differ in meaning.

A run is one language's side of a pair of parallel texts (for example the
Māori Parts of an Act and its English Parts). `tools/tereo_parity.py` lists
every element of a run that has a `label` child, in document order, and
writes one `labelsMatch` theorem per pair whose labels agree. The kernel
checks each one with `decide +kernel`.
-/

namespace NzLaw.TeReo

/-- One labelled element of a run. -/
structure Label where
  /-- Labelled ancestors inside the run. -/
  depth : Nat
  /-- The element's tag, e.g. "prov" or "label-para". -/
  tag : String
  /-- The label's text (Unicode NFC, spaces collapsed). -/
  raw : String
  /-- `denominator="no"`: the label is shown as written. Otherwise the
  stylesheet decorates it, e.g. brackets a paragraph's "b" as "(b)". -/
  written : Bool
  /-- The label compared: `raw`, less a container word (see `Label.sound`). -/
  number : String
  deriving DecidableEq, Repr

/-- Words that name a container in front of its number: Māori, then English. -/
def containerWords : List String :=
  ["Te Wāhanga ", "Wāhanga ", "Te Āpitihanga ", "Āpitihanga ", "Part ", "Schedule "]

/-- Labels that name a language run instead of numbering it. -/
def languageLabels : List String := ["Whakaritenga ki te reo Māori", "Provisions in English"]

/-- The number both language labels are compared as. -/
def languageNumber : String := "(language)"

/-- Tags whose decorated label is bracketed: subsections and paragraphs. -/
def bracketed (tag : String) : Bool := tag == "subprov" || tag == "label-para"

/-- `number` comes from `raw`: it is `raw`, `raw` less one container word,
`languageNumber` for a language label, or, for a subsection or paragraph
label written with its brackets, `raw` less them ("(b)" shown as written
is "b" bracketed by the stylesheet). -/
def Label.sound (l : Label) : Bool :=
  l.raw == l.number || containerWords.any (fun w => l.raw == w ++ l.number) ||
    (languageLabels.contains l.raw && l.number == languageNumber) ||
    (l.written && bracketed l.tag && l.raw == "(" ++ l.number ++ ")")

/-- What is compared of a label. -/
def Label.key (l : Label) : Nat × String × String := (l.depth, l.tag, l.number)

/-- A definition (`def-para`): how many labels of the run come before it
outside definitions, and the labels inside it. -/
structure Definition where
  after : Nat
  labels : List Label
  deriving DecidableEq, Repr

def Definition.key (d : Definition) : Nat × List (Nat × String × String) :=
  (d.after, d.labels.map Label.key)

/-- One side of a pair. -/
structure Run where
  main : List Label
  defs : List Definition
  deriving Repr

def Run.sound (r : Run) : Bool :=
  r.main.all Label.sound && r.defs.all (fun d => d.labels.all Label.sound)

/-- The Māori and English label sequences match: the same depths, tags and
numbers in the same order outside definitions, and the same definitions in
any order (each language lists its definitions in its own alphabetical
order). -/
def labelsMatch (mi en : Run) : Bool :=
  mi.sound && en.sound && mi.main.map Label.key == en.main.map Label.key &&
    (mi.defs.map Definition.key).isPerm (en.defs.map Definition.key)

/-! Synthetic examples, not from the statute book. -/

theorem example_container_words :
    labelsMatch ⟨[⟨0, "part", "Te Wāhanga 1", true, "1"⟩, ⟨1, "prov", "1", false, "1"⟩], []⟩
      ⟨[⟨0, "part", "Part 1", true, "1"⟩, ⟨1, "prov", "1", false, "1"⟩], []⟩ = true := by
  decide +kernel

theorem example_definitions_in_any_order :
    labelsMatch ⟨[⟨0, "prov", "2", false, "2"⟩], [⟨1, [⟨1, "label-para", "a", false, "a"⟩]⟩, ⟨1, []⟩]⟩
      ⟨[⟨0, "prov", "2", false, "2"⟩], [⟨1, []⟩, ⟨1, [⟨1, "label-para", "a", false, "a"⟩]⟩]⟩ = true := by
  decide +kernel

theorem example_brackets_written_or_added :
    labelsMatch ⟨[⟨0, "label-para", "b", false, "b"⟩], []⟩
      ⟨[⟨0, "label-para", "(b)", true, "b"⟩], []⟩ = true := by
  decide +kernel

theorem example_brackets_only_when_written :
    labelsMatch ⟨[⟨0, "label-para", "b", false, "b"⟩], []⟩
      ⟨[⟨0, "label-para", "(b)", false, "b"⟩], []⟩ = false := by
  decide +kernel

theorem example_brackets_only_for_subsections_and_paragraphs :
    labelsMatch ⟨[⟨0, "prov", "1", false, "1"⟩], []⟩ ⟨[⟨0, "prov", "(1)", true, "1"⟩], []⟩ = false := by
  decide +kernel

theorem example_order_differs :
    labelsMatch ⟨[⟨0, "prov", "1", false, "1"⟩, ⟨0, "prov", "2", false, "2"⟩], []⟩
      ⟨[⟨0, "prov", "2", false, "2"⟩, ⟨0, "prov", "1", false, "1"⟩], []⟩ = false := by
  decide +kernel

theorem example_number_must_come_from_label :
    labelsMatch ⟨[⟨0, "prov", "1", false, "2"⟩], []⟩ ⟨[⟨0, "prov", "2", false, "2"⟩], []⟩ = false := by
  decide +kernel

theorem example_moved_definition_differs :
    labelsMatch ⟨[⟨0, "prov", "2", false, "2"⟩, ⟨0, "prov", "3", false, "3"⟩], [⟨1, []⟩]⟩
      ⟨[⟨0, "prov", "2", false, "2"⟩, ⟨0, "prov", "3", false, "3"⟩], [⟨2, []⟩]⟩ = false := by
  decide +kernel

end NzLaw.TeReo
