---
name: "EduMind AI Design System"
description: "Deep-navy glassmorphic design system with indigo-violet-cyan aurora gradients, 20px rounded corners, Sora display typography, and high-contrast Inter body text."
---

## Overview

EduMind AI is a futuristic, AI-powered smart education platform built for students and teachers. The visual language pairs a deep-navy cosmic canvas with luminous indigo, violet, and cyan aurora gradients, layered glassmorphism cards, subtle gradient borders, and soft 3D depth shadows. Despite the bold, atmospheric depth, all interactive controls and editorial copy maintain crisp WCAG AA contrast so academic metrics, study roadmaps, and analytics stay effortless to scan.

## Colors

The color system is dark-first, anchored on a deep navy canvas (`#0D1322`) and elevated translucent slate-navy containers. Indigo, violet, and cyan provide the signature tri-color spectrum for primary actions, AI highlights, and aurora glows, while semantic status colors are reserved strictly for academic risk, mastery, and system feedback.

```yaml
colors:
  primary: "#C3C0FF"
  on-primary: "#1D00A5"
  primary-container: "#4F46E5"
  on-primary-container: "#FFFFFF"
  secondary: "#D2BBFF"
  on-secondary: "#3F008E"
  secondary-container: "#7C3AED"
  on-secondary-container: "#FFFFFF"
  tertiary: "#4CD7F6"
  on-tertiary: "#003640"
  tertiary-container: "#06B6D4"
  on-tertiary-container: "#080E1D"
  error: "#FFB4AB"
  on-error: "#690005"
  error-container: "#93000A"
  on-error-container: "#FFDAD6"
  success: "#34D399"
  on-success: "#022C22"
  warning: "#FBBF24"
  on-warning: "#451A03"
  background: "#0D1322"
  on-background: "#DDE2F8"
  surface: "#0D1322"
  surface-dim: "#080E1D"
  surface-bright: "#33394A"
  surface-container-lowest: "#080E1D"
  surface-container-low: "#151B2B"
  surface-container: "#191F2F"
  surface-container-high: "#242A3A"
  surface-container-highest: "#2F3445"
  on-surface: "#F1F4FF"
  on-surface-variant: "#C7C4D8"
  outline: "#918FA1"
  outline-variant: "#464555"
  indigo-glow: "#4F46E5"
  violet-glow: "#7C3AED"
  cyan-glow: "#06B6D4"
```

## Typography

**Sora** drives all display, section, and card headings with geometric precision and modern academic authority. **Inter** handles all body copy, navigation links, data labels, and tabular metrics (`tabular-nums`) for clean legibility across dense analytics and study roadmaps.

```yaml
typography:
  display-lg:
    fontFamily: "Sora"
    fontSize: 56px
    fontWeight: 700
    lineHeight: 62px
    letterSpacing: -1.2px
  display-lg-mobile:
    fontFamily: "Sora"
    fontSize: 32px
    fontWeight: 700
    lineHeight: 38px
    letterSpacing: -0.5px
  display-md:
    fontFamily: "Sora"
    fontSize: 44px
    fontWeight: 700
    lineHeight: 50px
    letterSpacing: -0.8px
  display-md-mobile:
    fontFamily: "Sora"
    fontSize: 28px
    fontWeight: 700
    lineHeight: 34px
    letterSpacing: -0.4px
  headline-lg:
    fontFamily: "Sora"
    fontSize: 36px
    fontWeight: 700
    lineHeight: 44px
    letterSpacing: -0.5px
  headline-lg-mobile:
    fontFamily: "Sora"
    fontSize: 24px
    fontWeight: 600
    lineHeight: 30px
    letterSpacing: -0.25px
  headline-md:
    fontFamily: "Sora"
    fontSize: 24px
    fontWeight: 600
    lineHeight: 32px
    letterSpacing: -0.2px
  headline-sm:
    fontFamily: "Sora"
    fontSize: 20px
    fontWeight: 600
    lineHeight: 28px
    letterSpacing: 0px
  title-lg:
    fontFamily: "Sora"
    fontSize: 18px
    fontWeight: 600
    lineHeight: 26px
    letterSpacing: 0px
  title-md:
    fontFamily: "Inter"
    fontSize: 16px
    fontWeight: 600
    lineHeight: 24px
    letterSpacing: 0px
  body-lg:
    fontFamily: "Inter"
    fontSize: 18px
    fontWeight: 400
    lineHeight: 28px
    letterSpacing: 0px
  body-md:
    fontFamily: "Inter"
    fontSize: 15px
    fontWeight: 400
    lineHeight: 24px
    letterSpacing: 0px
  body-sm:
    fontFamily: "Inter"
    fontSize: 13px
    fontWeight: 400
    lineHeight: 20px
    letterSpacing: 0px
  label-lg:
    fontFamily: "Inter"
    fontSize: 14px
    fontWeight: 600
    lineHeight: 18px
    letterSpacing: 0.1px
  label-md:
    fontFamily: "Inter"
    fontSize: 12px
    fontWeight: 600
    lineHeight: 16px
    letterSpacing: 0.3px
  label-sm:
    fontFamily: "Inter"
    fontSize: 12px
    fontWeight: 500
    lineHeight: 14px
    letterSpacing: 0.4px
```

## Layout & Spacing

Desktop layouts use a centered 12-column grid capped at `1280px` with `24px`–`32px` gutters and generous `96px` vertical section spacing. An 8px base rhythm governs all padding and gaps, keeping internal component spacing (`12px`–`24px`) distinct from macro section breaks (`64px`–`96px`).

```yaml
spacing:
  gutter-xs: 4px
  gutter-sm: 8px
  gutter-md: 16px
  gutter-lg: 24px
  gutter-xl: 32px
  section: 80px
  page-margin: 32px
```

## Elevation & Depth

Depth is achieved through layered glassmorphism (`backdrop-blur-xl` over semi-transparent `surface-container` fills), subtle 1px gradient borders (`indigo -> violet -> cyan` at low opacity), and soft, wide-diffused ambient shadows tinted with deep navy and indigo. Aurora glow radial gradients sit behind hero and CTA focal points without reducing foreground text contrast.

## Shapes

All primary bento cards, floating glass stat cards, and feature containers use `20px` rounded corners (`rounded-lg`) for a smooth, futuristic hardware-inspired feel. Nested inner chips and interactive badges step down to `12px` (`rounded`) or `9999px` (`rounded-full`) pills.

```yaml
rounded:
  sm: 8px
  DEFAULT: 12px
  md: 16px
  lg: 20px
  xl: 28px
  full: 9999px
```

## Motion & Micro-interaction

Interactive controls respond immediately (`150ms` ease-out) with subtle scale or border-luminance shifts. Floating stat cards and hero elements feel buoyant and calm, while `prefers-reduced-motion` is respected across all transitions.

```yaml
motion:
  state-change:
    duration: 150ms
    delay: 0ms
    timingFunction: ease-out
  surface-enter:
    duration: 280ms
    delay: 0ms
    timingFunction: cubic-bezier(0.2, 0, 0, 1)
  surface-exit:
    duration: 180ms
    delay: 0ms
    timingFunction: cubic-bezier(0.3, 0, 1, 1)
```

## Voice & Content Strategy

- **Tone:** Confident, clear, academically grounded, and encouraging — never generic hype.
- **Capitalisation:** Sentence case for all headings, labels, and CTAs.
- **Numbers:** Use `tabular-nums` for all mastery percentages, grade predictions, and time metrics.
- **Actions:** Verb-led CTAs (`Start Learning Free`, `Book School Demo`, `Explore Roadmap`).

## Components

Component implementations live as individual HTML sticker sheet files in
`components/`. Each file contains the canonical, styled HTML components with
`<!-- COMPONENT: name -->` comment markers. Read each file before use.

- **Badge** → `@components/badge.html` — `badge-numeric`, `badge-dot`
- **Button** → `@components/button.html` — `button-primary`, `button-icon`, `button-with-icon`
- **Card** → `@components/card.html` — `card-elevated`, `card-action`, `card-interactive`, `card-interactive-2`
- **Typography** → `@components/typography.html` — `typography-display`, `typography-body`, `typography-label`
