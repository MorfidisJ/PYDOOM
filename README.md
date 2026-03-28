# PYDOOM — 2.5D First-Person Shooter

A DOOM-inspired 2.5D FPS engine built in Python + pygame, implementing the core technologies that powered the original 1993 DOOM engine.

## How to Run

```bash
pip install pygame
python main.py
```

| Key | Action |
|---|---|
| WASD / Arrows | Move |
| Mouse | Look |
| Left Click | Shoot |
| TAB | Minimap |
| ESC | Quit |

---

## Architecture Overview

```mermaid
graph TD
    A["main.py<br/>Game Loop"] --> B["map_data.py<br/>Sector-Based Level"]
    A --> C["bsp.py<br/>BSP Tree Builder"]
    A --> D["renderer.py<br/>Column Renderer"]
    A --> E["player.py<br/>Movement & Shooting"]
    A --> F["sprite_objects.py<br/>Enemies & Items"]
    A --> G["weapon.py<br/>Shotgun System"]
    A --> H["textures.py<br/>Procedural Textures"]
    B --> C
    C --> D
    H --> D
    F --> D
    G --> D
    I["settings.py<br/>Constants"] -.-> A
    I -.-> D
    I -.-> E

    style A fill:#c92a2a,color:#fff
    style C fill:#1864ab,color:#fff
    style D fill:#5c940d,color:#fff
    style B fill:#e67700,color:#fff
```

---

## Binary Space Partitioning (BSP)

The BSP tree is the core data structure that makes efficient rendering possible. It pre-computes a spatial hierarchy of all walls so the renderer can draw them in perfect front-to-back order without per-frame sorting.

### How BSP Construction Works

```mermaid
flowchart TD
    Start["All Wall Segments"] --> Pick["Pick Best Partition Wall<br/>(minimize splits, balance tree)"]
    Pick --> Classify["Classify Each Wall<br/>vs. Partition Line"]
    Classify --> Front["FRONT<br/>Wall is in front<br/>of partition"]
    Classify --> Back["BACK<br/>Wall is behind<br/>partition"]
    Classify --> Span["SPANNING<br/>Wall crosses<br/>partition line"]
    Classify --> Co["COLINEAR<br/>Wall lies on<br/>partition line"]

    Span --> Split["Split Wall at<br/>Intersection Point"]
    Split --> FrontPart["Front Half → FRONT"]
    Split --> BackPart["Back Half → BACK"]

    Front --> FrontNode["Build Front Subtree<br/>(recurse)"]
    FrontPart --> FrontNode
    Back --> BackNode["Build Back Subtree<br/>(recurse)"]
    BackPart --> BackNode
    Co --> Node["Store with<br/>BSP Node"]

    FrontNode --> BSP["BSP Node<br/>partition + front + back"]
    BackNode --> BSP
    Node --> BSP

    style Start fill:#364fc7,color:#fff
    style BSP fill:#c92a2a,color:#fff
    style Split fill:#e67700,color:#fff
```

### Point Classification

Every point in space is classified as being on the **front** or **back** side of a partition line. This is the fundamental operation of BSP:

```
d = (x2-x1) × (py-y1) - (y2-y1) × (px-x1)

d > 0  →  FRONT (right side of wall)
d < 0  →  BACK  (left side of wall)
d ≈ 0  →  ON the line
```

### BSP Traversal for Rendering

```mermaid
flowchart TD
    Start["Start at BSP Root"] --> Side{"Which side of<br/>partition is the<br/>player on?"}

    Side -->|"FRONT"| RF["Render FRONT subtree<br/>(near walls first)"]
    RF --> RP["Render Partition Wall<br/>+ colinear walls"]
    RP --> RB["Render BACK subtree<br/>(far walls after)"]

    Side -->|"BACK"| RB2["Render BACK subtree<br/>(near walls first)"]
    RB2 --> RP2["Render Partition Wall<br/>+ colinear walls"]
    RP2 --> RF2["Render FRONT subtree<br/>(far walls after)"]

    RF --> Leaf{"Is subtree<br/>a leaf?"}
    RB --> Leaf
    RB2 --> Leaf
    RF2 --> Leaf
    Leaf -->|"Yes"| Draw["Draw all walls<br/>in this leaf"]
    Leaf -->|"No"| Start

    style Start fill:#364fc7,color:#fff
    style Draw fill:#5c940d,color:#fff
    style Side fill:#e67700,color:#fff
```

> **Key insight:** By visiting the side the player is on *first*, we render near walls before far walls. Combined with an occlusion buffer, this means we never draw hidden surfaces — just like DOOM.

---

## Rendering Pipeline

### Column-Based Wall Rendering

The renderer processes one screen column at a time — exactly like the original DOOM engine. Each wall is projected from 3D world space to 2D screen columns.

```mermaid
flowchart LR
    subgraph Transform["1. View Transform"]
        W["World Coords<br/>(wx, wy)"] --> C["Camera Coords<br/>(tx, tz)"]
    end

    subgraph Project["2. Projection"]
        C --> SX["Screen X =<br/>HALF_W + (tx/tz) × FOCAL"]
        C --> SY["Wall Top/Bot =<br/>HALF_H - (h/tz) × FOCAL"]
    end

    subgraph Draw["3. Column Draw"]
        SX --> Loop["For each column<br/>x_start → x_end"]
        SY --> Loop
        Loop --> Occ{"Column<br/>occluded?"}
        Occ -->|"Yes"| Skip["Skip"]
        Occ -->|"No"| Tex["Sample texture<br/>Apply lighting<br/>Draw column"]
    end

    style W fill:#364fc7,color:#fff
    style Tex fill:#5c940d,color:#fff
    style Skip fill:#868e96,color:#fff
```

### Occlusion Buffer

Two arrays track which screen rows are already filled per column:

```
upper_clip[x] = topmost row already drawn    (starts at 0)
lower_clip[x] = bottommost row already drawn (starts at HEIGHT-1)

Column is FULLY OCCLUDED when upper_clip[x] >= lower_clip[x]
```

```mermaid
flowchart TD
    subgraph Solid["Solid Wall (one-sided)"]
        S1["Draw ceiling<br/>upper_clip → wall_top"] --> S2["Draw textured wall<br/>wall_top → wall_bot"]
        S2 --> S3["Draw floor<br/>wall_bot → lower_clip"]
        S3 --> S4["Mark column<br/>FULLY OCCLUDED"]
    end

    subgraph Portal["Portal Wall (two-sided)"]
        P1["Draw upper wall<br/>(if back ceiling < front ceiling)"]
        P1 --> P2["Draw lower wall<br/>(if back floor > front floor)"]
        P2 --> P3["Update clip bounds<br/>to portal opening"]
        P3 --> P4["Column stays<br/>PARTIALLY OPEN"]
    end

    style S4 fill:#c92a2a,color:#fff
    style P4 fill:#5c940d,color:#fff
```

### Distance-Based Lighting

```
light_factor = (sector_light / 255) × (LIGHT_RANGE / (LIGHT_RANGE + distance))
light_factor = clamp(light_factor, AMBIENT, 1.0)
```

Distant walls fade to darkness. Each sector has its own base light level (0–255), creating atmospheric variation — bright outdoor areas, dim corridors, and pitch-dark tunnels.

---

## Sector-Based Map

The level is a 2D floor plan of **sectors** — polygonal regions with independent properties:

```mermaid
graph LR
    subgraph S0["Sector 0: Start Room"]
        A0["Floor: 0<br/>Ceiling: 220<br/>Light: 210"]
    end
    subgraph S1["Sector 1: Corridor"]
        A1["Floor: 0<br/>Ceiling: 150<br/>Light: 140"]
    end
    subgraph S2["Sector 2: Main Hall"]
        A2["Floor: 0<br/>Ceiling: 320<br/>Light: 230"]
    end
    subgraph S4["Sector 4: Dark Corridor"]
        A4["Floor: 0<br/>Ceiling: 130<br/>Light: 70"]
    end
    subgraph S5["Sector 5: Equipment Room"]
        A5["Floor: 32 ↑<br/>Ceiling: 200<br/>Light: 170"]
    end

    S0 -->|"portal"| S1
    S1 -->|"portal"| S2
    S0 -->|"portal"| S4
    S4 -->|"portal"| S5

    style S0 fill:#364fc7,color:#fff
    style S4 fill:#495057,color:#fff
    style S5 fill:#e67700,color:#fff
```

- **Portals** (two-sided walls) connect sectors — the renderer sees through them
- **Height differences** create steps (auto-climb ≤24 units), ledges, and platforms
- **No room-over-room** — the map is inherently 2D, heights are simulated

---

## Sprite Rendering (Billboarding)

All entities (enemies, items, barrels) are 2D images that always face the player:

```mermaid
flowchart TD
    Collect["Collect all sprites<br/>in camera view"] --> Sort["Sort by distance<br/>(far → near)"]
    Sort --> Project["Project each sprite<br/>to screen position"]
    Project --> Clip["For each sprite column:<br/>check depth buffer"]
    Clip --> Behind{"Behind<br/>a wall?"}
    Behind -->|"Yes"| Skip["Skip column"]
    Behind -->|"No"| Light["Apply sector lighting"]
    Light --> Draw["Draw lit sprite column<br/>with alpha blending"]

    style Collect fill:#364fc7,color:#fff
    style Draw fill:#5c940d,color:#fff
    style Skip fill:#868e96,color:#fff
```

---

## Enemy AI State Machine

```mermaid
stateDiagram-v2
    [*] --> Idle
    Idle --> Chase: Player within sight range
    Chase --> Attack: Player within attack range
    Chase --> Idle: Player too far
    Attack --> Chase: Attack executed
    Chase --> Pain: Took damage
    Pain --> Chase: Pain timer expires
    Attack --> Pain: Took damage
```

---

## Project Structure

| File | Lines | Purpose |
|---|---|---|
| `settings.py` | ~40 | Display, player, rendering constants |
| `textures.py` | ~190 | Procedural wall/sprite/weapon textures |
| `map_data.py` | ~170 | 7-sector level with auto-generated walls |
| `bsp.py` | ~170 | BSP tree construction & traversal |
| `renderer.py` | ~480 | Column-based rendering engine |
| `player.py` | ~130 | Movement, collision, shooting |
| `sprite_objects.py` | ~160 | Enemy AI, items, billboarding |
| `weapon.py` | ~60 | Shotgun animation system |
| `main.py` | ~170 | Game loop, screens, HUD |

**Dependencies:** `pygame` only — no external assets, everything is procedurally generated.

---
## Author

- John Morfidis
