# Design doc

Version 1. The approved design of this company's product, written by Runa from the founder's approvals in the art section. Do not edit it by hand: the next approval rewrites it, and the decision log keeps every approval.

## Design tokens

The tokens below are also in [tokens.json](tokens.json), in the Design Tokens Community Group (DTCG) format 2025.10, written with this doc from the same values.

### Colours

_From draft 3, Control Room._

Custom properties:
- `--bg`: `#0b0e12` (used 3 times via var())
- `--blue`: `#5aa9ff` (used 5 times via var())
- `--card`: `#141a21` (used 3 times via var())
- `--green`: `#3fcf8e` (used 3 times via var())
- `--line`: `#232c37` (used 6 times via var())
- `--mute`: `#93a1b2` (used 8 times via var())
- `--rail`: `#10151b` (used once via var())
- `--red`: `#ff7a85` (used 4 times via var())
- `--teal`: `#2fd4c4` (used 4 times via var())
- `--text`: `#e6edf3` (used 4 times via var())

Colour values, most used first:
- `#34414f` (used 2 times)
- `#03110f` (used once)
- `#080a0d` (used once)
- `#0b0e12` (used once)
- `#10151b` (used once)
- `#10223a` (used once)
- `#141a21` (used once)
- `#1d5a40` (used once)
- `#232c37` (used once)
- `#27456e` (used once)
- `#2b1519` (used once)
- `#2fd4c4` (used once)
- `#3fcf8e` (used once)
- `#5aa9ff` (used once)
- `#93a1b2` (used once)
- `#aab5c3` (used once)
- `#b7c3d1` (used once)
- `#e6edf3` (used once)
- `#ff7a85` (used once)

### Spacing

_From draft 3, Control Room._

Scale: `.1rem`, `.15rem`, `.3rem`, `.4rem`, `.5rem`, `.6rem`, `.65rem`, `.75rem`, `.8rem`, `1rem`, `1.25rem`, `1.5rem`, `2rem`.

Margin, padding and gap values, most used first:
- `1rem` (used 10 times)
- `.5rem` (used 8 times)
- `1.5rem` (used 6 times)
- `.6rem` (used 4 times)
- `.75rem` (used 4 times)
- `.15rem` (used 3 times)
- `.4rem` (used 2 times)
- `1.25rem` (used 2 times)
- `.1rem` (used once)
- `.3rem` (used once)
- `.65rem` (used once)
- `.8rem` (used once)
- `2rem` (used once)

### Typography

_From draft 3, Control Room._

Font families:
- `system-ui, sans-serif` (used once)
- `ui-monospace, monospace` (used once)

Font sizes:
- `.85rem` (used 3 times)
- `.8rem` (used 3 times)
- `.75rem` (used 2 times)
- `.7rem` (used 2 times)
- `.78rem` (used once)
- `.9rem` (used once)
- `1.15rem` (used once)
- `1.1rem` (used once)
- `1.4rem` (used once)
- `1rem` (used once)

Font weights:
- `700` (used 2 times)

Line heights:
- `1.6` (used once)
- `1.9` (used once)

Font shorthands:
- `inherit` (used 2 times)

### Colour roles

_From draft 3, Control Room._

Colour roles (custom properties holding one colour), by name:
- `bg`: `#0b0e12`
- `blue`: `#5aa9ff`
- `card`: `#141a21`
- `green`: `#3fcf8e`
- `line`: `#232c37`
- `mute`: `#93a1b2`
- `rail`: `#10151b`
- `red`: `#ff7a85`
- `teal`: `#2fd4c4`
- `text`: `#e6edf3`

### Type scale

_From draft 3, Control Room._

Type scale, smallest first:
- `.tag`: `.7rem`
- `.stats div`: `.75rem`
- `.log`: `.78rem`, line height `1.6`
- `.sys`: `.8rem`, line height `1.9`
- `.bar span`: `.85rem`
- `select`: `.9rem`
- `.job h3`: `1rem`
- `.bar h2`: `1.1rem`
- `aside h1`: `1.15rem`
- `.stats strong`: `1.4rem`

### Radius

_From draft 3, Control Room._

Corner radii, smallest first:
- `.2rem`
- `.3rem`
- `.4rem`
- `.5rem`
- `.75rem`
- `50%`

## Components

_From draft 3, Control Room._

Control Room: Inspired by operations consoles and CI pipeline views: a left rail holds the drop zone, language pair and a summary of the queue; the main area shows the job cards as pipeline lanes.

Class-named elements, in the order they first appear:
- `.app` on `div` (1)
- `.drop` on `div` (1)
- `.lang` on `div` (1)
- `.stats` on `div` (1)
- `.sys` on `div` (1)
- `.bar` on `div` (1)
- `.job` on `article` (4)
- `.row` on `div` (4)
- `.meta` on `div` (4)
- `.tag` on `span` (4)
- `.lane` on `div` (4)
- `.node` on `div` (20)
- `.log` on `div` (1)
- `.dl` on `div` (1)
- `.errbox` on `div` (1)

Semantic blocks: `main` (1), `aside` (1), `article` (4), `button` (1).

## UI rules

_From draft 3, Control Room._

Default rules:
- One UI language: English. Every label, message, placeholder and sample text is in English.
- Empty states: every list, table and page that can be empty says what is missing and what to do next.
- Loading states: every view that waits for data shows that it is loading, in place of the content it waits for.
- Error states: every failure says what went wrong and how to recover, next to where it happened.

## Decision log

### 1. 2026-12-01: the product, round 2

Run `af27d3bf-b8eb-487b-84a6-f29727e22495`, round `4b8aa6b2-c2d1-4667-bc8a-507765016fda`, approval `51eba268-301e-4b47-80f0-bb0c49ebe3f4`.

Answers to the rounds' questions:
- Round 1: chose 'Cards with pipeline' (draft 2)

Chosen:
- Colours: draft 3, Control Room
- Spacing: draft 3, Control Room
- Typography: draft 3, Control Room
- Components: draft 3, Control Room
- UI rules: draft 3, Control Room
- Colour roles: draft 3, Control Room
- Type scale: draft 3, Control Room
- Radius: draft 3, Control Room

Why: no reason given

Rejected:
- draft 1, Same Page, Dark Cards: no reason given
- draft 2, Studio Queue: no reason given
