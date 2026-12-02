# Design principles

The guide the design session composes every screen by (brief #2296, ADR-0951). Each principle is distilled from
established public practice and names its source in words; `Held by:` says whether a kit check holds it (`check`, with
what holds it) or it is the designer's and the reviewer's judgement (`design-review.md` scores it). A design skill of a
pinned pack (SPEC-0077) may add to this guide; it never weakens a kit check.

## Hierarchy and layout

1. One main action per screen, drawn as the one primary button; every other action is secondary or a link. Source: visual hierarchy practice; Material 3 and Apple's Human Interface Guidelines. Held by: judgement.
2. The most important thing on the screen is the largest or the strongest in contrast, and it comes first in reading order. Source: visual hierarchy practice. Held by: judgement.
3. Group what belongs together and separate groups by space before lines or boxes. Source: the Gestalt principle of proximity. Held by: judgement.
4. Space comes from one 8-point grid: the standard's spacing tokens, never a value between them. Source: the 8-point grid of Material Design. Held by: check (the standard's tokens; a theme sets no spacing token).
5. Text, inputs and buttons share left edges; a screen has few alignment lines. Source: grid layout practice. Held by: judgement.
6. Line length of body text stays near 45 to 75 characters on a wide screen. Source: typographic practice. Held by: judgement.
7. A web layout reflows from 360 px to wide at the standard's breakpoints, with no sideways scroll. Source: responsive web design practice; WCAG 2.2 success criterion 1.4.10 Reflow. Held by: check (the reflow record and the fixed-width rule).
8. A web page shows a desktop, a tablet and a phone width in its frame; the main action is visible at each. Source: responsive web design practice. Held by: check (the browser frame's width switch); judgement.
9. Whitespace is part of the design: a crowded screen is split, not shrunk. Source: visual hierarchy practice. Held by: judgement.
10. Density follows the chosen look: calm is spacious, bold is compact, playful is comfortable. Source: the kit's presets (ADR-0945). Held by: check (the theme's layout block).

## Type

11. One type scale: the standard's font-size tokens, never a size between them. Source: modular type scale practice. Held by: check (the standard's tokens).
12. At most two families: the chosen heading and body fonts of the brand kit, shipped as files. Source: typographic practice. Held by: check (the catalogue's hashes).
13. Body text is at least 16 px; captions and labels are not below 12 px. Source: Material 3 type scale; Apple's Human Interface Guidelines. Held by: check (the standard's tokens).
14. Headings say what the screen is for in a few words, in sentence case. Source: content design practice. Held by: judgement.
15. Weight and size mark hierarchy; colour alone never does. Source: WCAG 2.2 success criterion 1.4.1 Use of Color. Held by: judgement.

## Colour and contrast

16. Colour comes from roles (background, surface, text, accent, status), never a raw value on a page. Source: design token practice; Material 3 colour roles. Held by: check (the colour rule of `check_design.py`).
17. Text contrast is at least 4.5:1, and large text and UI parts at least 3:1, in light and dark. Source: WCAG 2.2 success criteria 1.4.3 and 1.4.11. Held by: check (the computed contrast).
18. The accent marks the main action and the current place; it is not a decoration. Source: Material 3 colour roles. Held by: judgement.
19. Status is a word as well as a colour: success, warning, error and information each say so. Source: WCAG 2.2 success criterion 1.4.1. Held by: check (status words, rule 3 of the theme).
20. Dark mode is designed, not inverted: every pairing passes contrast in light and dark or is not offered. Source: Material 3 dark theme guidance. Held by: check (the palettes and the contrast).

## Components and consistency

21. A component looks and acts the same on every screen: one button style per role, one list row, one card. Source: Nielsen's usability heuristic 4, consistency and standards. Held by: check (the pattern library's classes); judgement.
22. Native controls first: button, input, select and link, each with a visible label. Source: WCAG 2.2 success criteria 1.3.1 and 4.1.2. Held by: check (the access checks).
23. Icons come from the kit's one set, with a label beside them on tabs and primary actions. Source: Material 3 and Apple's Human Interface Guidelines on icon labels. Held by: check (the icon file's hash and the tab check).
24. Cards group one thing each, on the surface colour with the first elevation. Source: Material 3 cards. Held by: judgement.
25. Forms ask only what is needed, one column, labels above fields, errors beside the field. Source: form design practice; WCAG 2.2 success criterion 3.3.1. Held by: judgement.
26. Destructive actions ask to confirm and say what will be lost. Source: Nielsen's usability heuristic 5, error prevention. Held by: judgement.

## Mobile

27. A phone app has at most five bottom tabs, each an icon above a short label. Source: Material 3 navigation bar; Apple's Human Interface Guidelines tab bars. Held by: check (the bottom tab rule).
28. Touch targets are at least 44 px on iOS and 48 px on Android, with space between them. Source: Apple's Human Interface Guidelines; Material 3. Held by: check (the touch target rule).
29. The top app bar holds the title and a back control; actions beyond two go into a menu. Source: Material 3 top app bar; Apple's navigation bar. Held by: judgement.
30. A bottom sheet holds a short task over its context; a full task gets its own screen. Source: Material 3 bottom sheets; Apple's sheets. Held by: judgement.
31. Content stays inside the safe areas: the status bar and the home indicator are never covered. Source: Apple's Human Interface Guidelines layout. Held by: check (the phone frame's safe areas).
32. The main action sits within the thumb's reach, near the bottom of a phone screen. Source: mobile ergonomics practice. Held by: judgement.

## States and feedback

33. Every screen designs its empty, loading, error and success states. Source: Nielsen's usability heuristic 1, visibility of system status. Held by: check (the inventory's states); judgement.
34. An empty state says why it is empty and offers the next step as a button. Source: empty state design practice. Held by: judgement.
35. An error says what happened and how to fix it, in plain words, never a code alone. Source: Nielsen's usability heuristic 9. Held by: judgement.
36. Loading shows where the content will be; a long wait says how long. Source: Nielsen's usability heuristic 1. Held by: judgement.
37. Success confirms what was done and what happens next. Source: Nielsen's usability heuristic 1. Held by: judgement.
38. Offline is a banner with what still works, never a blank screen. Source: offline-first design practice. Held by: check (the offline banner pattern); judgement.

## Words and tone

39. The words use the chosen voice: friendly, professional or simple and local, the same on every screen. Source: content design practice; the brand kit (amendment 291). Held by: judgement.
40. Buttons say the action as a verb: "Book the ride", not "Submit". Source: content design practice. Held by: judgement.
41. Plain words of the person's domain; no jargon of the kit or of developers. Source: Nielsen's usability heuristic 2, match with the real world. Held by: judgement.
42. Example data is invented and looks real: names, amounts and dates of the product, never "lorem ipsum". Source: prototyping practice; the kit's data guard. Held by: check (the fixture guard and the placeholder rule).
43. A second language is written for its readers, in its own script with the font that covers it. Source: internationalisation practice. Held by: check (the page's lang); judgement.

## Brand

44. The logo appears once per screen at most, in the app bar or the header; it never replaces the title. Source: brand practice. Held by: judgement.
45. The brand shows through the accent, the typeface and the voice, not through decoration. Source: brand practice. Held by: judgement.
46. A logo is a plain SVG with no embedded image, font or script. Source: the kit's prototype rules (rule 5). Held by: check (the logo check).

## Access

47. Every interaction works with a keyboard and shows a visible focus. Source: WCAG 2.2 success criteria 2.1.1 and 2.4.7. Held by: check (the focus token); judgement.
48. Images that carry meaning have a text alternative; decorative ones are hidden from readers. Source: WCAG 2.2 success criterion 1.1.1. Held by: check (the access checks).
49. Motion is short and respects a reduced-motion setting. Source: WCAG 2.2 success criterion 2.3.3. Held by: check (the standard's reduced-motion rule).
50. The prototype makes no request outside its folder: fonts, icons and logo are files beside the pages. Source: the kit's prototype rules (rule 5). Held by: check (the link and url checks).
