---
name: Autonomous Precision
colors:
  surface: '#0b1326'
  surface-dim: '#0b1326'
  surface-bright: '#31394d'
  surface-container-lowest: '#060e20'
  surface-container-low: '#131b2e'
  surface-container: '#171f33'
  surface-container-high: '#222a3d'
  surface-container-highest: '#2d3449'
  on-surface: '#dae2fd'
  on-surface-variant: '#bcc8d1'
  inverse-surface: '#dae2fd'
  inverse-on-surface: '#283044'
  outline: '#86929a'
  outline-variant: '#3d484f'
  surface-tint: '#75d1ff'
  primary: '#92d9ff'
  on-primary: '#003548'
  primary-container: '#00c2ff'
  on-primary-container: '#004c66'
  inverse-primary: '#006688'
  secondary: '#f5fff5'
  on-secondary: '#003920'
  secondary-container: '#00ffa3'
  on-secondary-container: '#007146'
  tertiary: '#ffc498'
  on-tertiary: '#4e2600'
  tertiary-container: '#ff9d48'
  on-tertiary-container: '#6e3800'
  error: '#ffb4ab'
  on-error: '#690005'
  error-container: '#93000a'
  on-error-container: '#ffdad6'
  primary-fixed: '#c2e8ff'
  primary-fixed-dim: '#75d1ff'
  on-primary-fixed: '#001e2b'
  on-primary-fixed-variant: '#004d67'
  secondary-fixed: '#52ffac'
  secondary-fixed-dim: '#00e290'
  on-secondary-fixed: '#002111'
  on-secondary-fixed-variant: '#005231'
  tertiary-fixed: '#ffdcc4'
  tertiary-fixed-dim: '#ffb77f'
  on-tertiary-fixed: '#2f1500'
  on-tertiary-fixed-variant: '#6f3900'
  background: '#0b1326'
  on-background: '#dae2fd'
  surface-variant: '#2d3449'
typography:
  headline-lg:
    fontFamily: Space Grotesk
    fontSize: 24px
    fontWeight: '700'
    lineHeight: 32px
    letterSpacing: -0.02em
  headline-md:
    fontFamily: Space Grotesk
    fontSize: 18px
    fontWeight: '600'
    lineHeight: 24px
  body-lg:
    fontFamily: JetBrains Mono
    fontSize: 16px
    fontWeight: '400'
    lineHeight: 24px
  body-sm:
    fontFamily: JetBrains Mono
    fontSize: 13px
    fontWeight: '500'
    lineHeight: 18px
  label-caps:
    fontFamily: Space Grotesk
    fontSize: 11px
    fontWeight: '700'
    lineHeight: 16px
    letterSpacing: 0.1em
  telemetry-data:
    fontFamily: JetBrains Mono
    fontSize: 14px
    fontWeight: '700'
    lineHeight: 20px
rounded:
  sm: 0.125rem
  DEFAULT: 0.25rem
  md: 0.375rem
  lg: 0.5rem
  xl: 0.75rem
  full: 9999px
spacing:
  unit: 4px
  container-padding: 1.5rem
  gutter: 1rem
  module-gap: 0.75rem
  safe-area-margin: 2rem
---

## Brand & Style

This design system is engineered for high-stakes, real-time Advanced Driver Assistance Systems (ADAS). The brand personality is **Technical, Alert, and Precise**, designed to instill confidence in AI-driven navigation while ensuring critical safety information is never missed.

The visual style is a hybrid of **Corporate Modern** and **Functional Futurism**. It utilizes a deep-space dark theme to minimize eye fatigue during night driving, paired with high-frequency accent colors that mimic cockpit instrumentation. The aesthetic prioritizes legibility and rapid data processing over decorative elements, using subtle "glass" overlays to maintain depth without distracting the user. 

The Vietnamese language context is handled with specific attention to character clarity and vertical rhythm, ensuring that accented glyphs remain legible even in high-density data views.

## Colors

The palette is rooted in a "Deep Sea" dark mode, providing maximum contrast for active signals.

*   **Primary (#00C2FF):** Used for active states, selected navigation tabs, and system-confirmed data points.
*   **Secondary (#00FFA3):** Reserved for "Safe" or "Normal" statuses (e.g., Good Lane Keeping, FPS metrics). It represents system health.
*   **Tertiary/Alerts:** A range of high-visibility oranges (#FF8A00) and reds are used strictly for telemetry warnings and hazardous "DANGER" zones.
*   **Neutral & Surface:** The background uses a very dark navy (#0F172A) to prevent pure-black "crushing" of details. UI containers use a slightly lighter slate (#1E293B) with thin borders to define hierarchy.

## Typography

The typography system uses a dual-font approach to balance branding with technical utility. 

**Space Grotesk** is used for structural headings, navigation, and labels. Its geometric, wide apertures provide a futuristic feel that remains highly readable at various weights.

**JetBrains Mono** is the workhorse for all telemetry, coordinates, and real-time logs. The monospaced nature ensures that fluctuating numbers (like FPS or distance offsets) do not cause visual "jittering" as digits change, maintaining a stable layout for the driver.

For Vietnamese characters, ensure the `JetBrains Mono` version includes the full Latin Extended set to prevent "tofu" or mismatched glyph heights on accented vowels.

## Layout & Spacing

The layout utilizes a **Fixed Grid** model optimized for wide-screen vehicle displays (16:9 or 21:9 aspect ratios). 

*   **Structure:** A top-level global header houses branding and role selection. Below, a secondary navigation bar provides sub-system controls (HUD, Dashboard, Calibration).
*   **Main Viewport:** The central area is reserved for the 3D environmental projection. Overlays (HUD elements) are anchored to the corners to keep the central "driving path" clear.
*   **Information Density:** High density is achieved through 12px and 16px spacing increments. Grouped telemetry data should use a tight 4px or 8px vertical gap to show relationship.
*   **Responsive Reflow:** On smaller screens (Tablets), the side telemetry panels collapse into bottom-aligned expandable drawers, while the main visual feed maintains its aspect ratio.

## Elevation & Depth

Visual hierarchy is established through **Tonal Layers** and **Luminous Outlines** rather than traditional shadows.

1.  **Base Layer:** The darkest shade (#0F172A).
2.  **Container Layer:** A slightly lighter shade (#1E293B) with a 1px solid border in a muted neutral or the status color (e.g., a red border for danger zones).
3.  **Overlay Layer:** Semi-transparent "Glass" panels (Background blur: 12px, Opacity: 60%) are used for floating alerts that appear over the live camera feed.
4.  **Luminance:** Active elements utilize an outer glow (drop-shadow with 0px spread and high blur) in their respective status color (Primary Blue or Warning Orange) to simulate a glowing hardware display.

## Shapes

The design system uses a **Soft (0.25rem)** roundedness profile. This creates a technical, "machined" look that is less aggressive than sharp corners but more professional than fully rounded consumer interfaces.

*   **Standard Components:** 4px border radius.
*   **Action Buttons:** 6px border radius.
*   **Status Tags/Pills:** Fully rounded (pill-shaped) for quick differentiation from structural data boxes.
*   **Bounding Boxes:** In the AI view, object detection boxes use sharp (0px) corners to emphasize mathematical precision.

## Components

*   **Buttons:** Action buttons use solid fills of the primary or secondary color with dark text. Utility buttons (e.g., "Upload Video") use a ghost style with 1px borders and icons.
*   **Status Badges:** Use a "Signal" icon paired with capitalized text. Backgrounds are high-saturation with low-opacity (20%) of the status color.
*   **Telemetry Cards:** Rectangular containers with a header row. Data points inside should follow the pattern: `Label : Value`. Values should be highlighted in Secondary Green or Primary Blue.
*   **Alert Banners:** Large, centered overlays with a 2px glowing border. Use a high-contrast background (Red or Orange) with white bold text for immediate driver attention.
*   **Tabs:** Horizontal bars with a 2px bottom indicator for the active state. Use "Space Grotesk" for tab labels to maintain the technical brand voice.
*   **Input Fields:** Dark background fields with a focus state that turns the entire border Primary Blue.