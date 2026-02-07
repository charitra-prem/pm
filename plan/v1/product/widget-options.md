# Enhanced GitHub Metrics - Widget Options

## Option 1: Team Velocity Widget (Recommended)
Shows commit activity + PR health in one view

```
┌─ Team Velocity ──────────────────────────┐
│                                          │
│  Last 7 Days: 25 commits                 │
│  ┌─────────────┐                         │
│  │ ████████████│  g-laz77      12       │
│  │ ██████░░░░░░│  charitra      7       │
│  │ ████░░░░░░░░│  surya         4       │
│  │ ██░░░░░░░░░░│  biswaroop     2       │
│  └─────────────┘                         │
│                                          │
│  PR Health:                              │
│  ├─ Open: 1  ├─ Avg Age: 3 days         │
│  ├─ Merged: 2  ├─ Reviewed: 100%        │
│  └─ Stale (>7d): 0                       │
│                                          │
└──────────────────────────────────────────┘
```

## Option 2: Work In Progress Widget
Active branches + pending reviews

```
┌─ Work In Progress ───────────────────────┐
│                                          │
│  Active Branches:                        │
│  ├─ feat/minimized-sidebar  (g-laz77)   │
│  ├─ feat/profile-avatar     (g-laz77)   │
│  └─ feat/connectors         (biswaroop) │
│                                          │
│  Pending Reviews:                        │
│  ⚠ #1 connectors + gmailagent           │
│    └─ Open 3 days, no reviews yet       │
│                                          │
│  Recent Merges:                          │
│  ✓ #13 test/all-features → main         │
│                                          │
└──────────────────────────────────────────┘
```

## Option 3: Code Quality Widget
CI status + merge metrics

```
┌─ Code Quality ───────────────────────────┐
│                                          │
│  CI Status (Last 10 builds):             │
│  ┌────────────────────────────┐          │
│  │ ✅✅✅✅✅✅✅✅❌✅ │ 90% pass   │
│  └────────────────────────────┘          │
│                                          │
│  Merge Metrics:                          │
│  ├─ Avg PR lifetime: 2.3 days           │
│  ├─ Reviews per PR: 1.5                 │
│  └─ Revert rate: 0%                     │
│                                          │
│  ⚠ 1 failing check in prem-agents       │
│                                          │
└──────────────────────────────────────────┘
```

## Option 4: Consolidated Dev Health (BEST - replaces 2 widgets)
Everything important in one compact widget

```
┌─ Dev Health ─────────────────────────────┐
│                                          │
│  Activity (7d)     PR Health             │
│  ████████████ 25   Open: 1               │
│  ██████░░░░░░ 12   Stale: 0              │
│  ████░░░░░░░░  7   Avg Age: 3d           │
│                  Reviewed: 100%          │
│                                          │
│  ⚠ #1 connectors (3d, unreviewed)       │
│  ✅ CI: 9/10 passing                     │
│                                          │
│  Top: g-laz77 (12 commits, 2 PRs)       │
│                                          │
└──────────────────────────────────────────┘
```

## Recommendation

**Replace current "GitHub Activity" + "Stakeholders" with Option 4 (Dev Health)**

Benefits:
- 2 widgets → 1 widget (simpler)
- Shows velocity + quality + blockers
- Highlights actionable items (stale PRs, failing CI)
- Compact but comprehensive

Want me to implement Option 4?
