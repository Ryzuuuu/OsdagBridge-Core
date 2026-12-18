from osdagbridge_core.core.utils.common import *
from osdagbridge_core.core.bridge_types.plate_girder.defaults import BASIC_INPUT_DICT

"""
Field definition tuple schema:
    (key, display_label, ui_type, values, is_visible, validator, ui_config_dict)

ui_type values:
    TYPE_MODULE   → module marker, skipped by dock
    TYPE_TITLE    → opens a new QGroupBox section
    TYPE_COMBOBOX → dropdown field
    TYPE_TEXTBOX  → text/numeric input field
    TYPE_BUTTON   → action button row
    TYPE_NOTE     → hidden label, shown/hidden by domain logic

ui_config_dict recognised keys:
    # Layout / container
    container           : "main" | "superstructure" | ...
    show_group_title    : bool (default True) — for TYPE_TITLE only
    container_label     : str  — display name for the collapsible wrapper
    add_stretch         : bool — adds stretch after widget in the row

    # Initial value
    default             : initial widget value — single source of truth

    # TYPE_TEXTBOX — placeholder
    placeholder         : str  — static placeholder text
    placeholder_dynamic : str  — name of an InputDock method that returns
                                  the placeholder string; called on init and
                                  whenever a dependency changes.
                                  e.g. "_carriageway_placeholder_text"

    # TYPE_TEXTBOX — callbacks
    on_editing_finished : str | list[str] — InputDock method name(s) called
                          on editingFinished signal

    # TYPE_COMBOBOX — behaviour
    disabled_options    : list[str] — option text values that are greyed-out
                          and non-selectable in the dropdown
    is_material_field   : bool — enables Custom material flow + info (ℹ) button
    member_type         : "Girder" | "Deck" — used when is_material_field=True
                          to route MaterialPropertiesDialog + sync logic

    # TYPE_COMBOBOX — callbacks
    on_changed          : str | list[str] — InputDock method name(s) connected
                          to currentTextChanged signal
    trigger_on_init     : bool — fire on_changed handler(s) once on widget
                          creation with the initial value (default False)

    # TYPE_BUTTON
    action              : str  — InputDock method name called on click
    button_label        : str  — button face text (default "Modify Here")

    # TYPE_NOTE
    attr                : str  — attribute name to set on InputDock so domain
                          logic can call .setVisible() on the label
    
    # For requied field, tupple[6]["required"] = True, InputDock will check 
      if the value is filled before design, if not, show error and prevent design.

    # Required field also automatically adds the '*' symbol after the display label, e.g. "Project Location*"
"""


class FrontendData:
    """Backend state store for Highway Bridge Design."""

    def __init__(self):
        self.module_key           = KEY_MODULE_PLATE_GIRDER
        self.design_status        = False
        self.design_button_status = False
        self._input_state:  dict[str, object] = {}
        self._output_state: dict[str, object] = {}

    # ── State getters / setters ───────────────────────────────────────────────

    def set_output_value(self, key: str, value):
        if key:
            self._output_state[key] = value

    def get_output_value(self, key: str, default=None):
        return self._output_state.get(key, default) if key else default

    # ── UI field definitions ──────────────────────────────────────────────────

    def input_values(self):
        """
        Structured list of input field definitions for the InputDock.

        Rules:
          - tuple[1] is the sole display label.
          - metadata["default"] is the sole source of initial widget values.
          - TYPE_BUTTON rows sit inline like any other field.
          - TYPE_NOTE rows are hidden labels revealed by domain logic.
          - TYPE_TITLE metadata carries only container/show_group_title.
          - All per-field validation, placeholders, callbacks, and material
            behaviour are declared here — InputDock has no key-specific logic.
        """
        steel_properties = connectdb("Steel_Grade_Properties")
        concrete_properties = connectdb("Concrete_Grade_Properties")

        # Remove some concrete grades for deck slab
        for grade in ["M15", "M20", "M25", "M30", "M35"]:
            concrete_properties.remove(grade)

        return [
            # ── Module marker ─────────────────────────────────────────────────
            (KEY_MODULE_PLATE_GIRDER, None, TYPE_MODULE, None, True, "No Validator", {}),

            # ── Type of Structure ─────────────────────────────────────────────
            (KEY_SECTION_STRUCTURE, DISP_TITLE_STRUCTURE, TYPE_TITLE, None, True, "No Validator",
                {"container": "main"}),

            (KEY_STRUCTURE_TYPE, KEY_DISP_STRUCTURE_TYPE, TYPE_COMBOBOX, VALUES_STRUCTURE_TYPE,
                True, "No Validator",
                {
                    "default":          BASIC_INPUT_DICT.get(KEY_STRUCTURE_TYPE),
                    "disabled_options": ["Other"],
                }),

            # ── Project Location ──────────────────────────────────────────────
            (KEY_SECTION_PROJECT, DISP_TITLE_PROJECT, TYPE_TITLE, None, True, "No Validator",
                {
                    "container": "main",
                    "show_group_title": False
                }),

            (KEY_PROJECT_LOCATION, "Project Location", TYPE_BUTTON, None, True, "No Validator",
                {
                    "action":       "show_project_location_dialog",
                    "button_label": "Select Location",
                    "required":      True,
                    "post_row": {
                        "kind": "info_row",
                        "icon": ":/vectors/location_pin.svg",
                    },
                }),

            # ── Geometric Details ─────────────────────────────────────────────
            (KEY_SECTION_GEOMETRIC, DISP_TITLE_GEOMETRIC, TYPE_TITLE, None, True, "No Validator",
                {"container": "superstructure"}),

            (KEY_SPAN, KEY_DISP_SPAN, TYPE_TEXTBOX, None, True, "Double Validator",
                {
                    "placeholder": f"{SPAN_MIN}–{SPAN_MAX} m",
                    "required":    True,
                }),

            (KEY_CARRIAGEWAY_WIDTH, KEY_DISP_CARRIAGEWAY_WIDTH, TYPE_TEXTBOX, None,
                True, "Double Validator",
                {
                    "placeholder_dynamic": "_carriageway_placeholder_text",
                    "required":            True,
                }),

            (KEY_INCLUDE_MEDIAN, "Include Median", TYPE_COMBOBOX, VALUES_NO_YES,
                True, "No Validator",
                {
                    "default":         BASIC_INPUT_DICT.get(KEY_INCLUDE_MEDIAN),
                    "add_stretch":     True,
                    # When median toggle changes, refresh the carriageway placeholder
                    # and silently re-validate the carriageway width.
                    "on_changed":      [
                        "_update_carriageway_placeholder",
                        "_validate_carriageway_width_silent",
                        "_on_include_median_changed",
                    ],
                }),

            (KEY_FOOTPATH, KEY_DISP_FOOTPATH, TYPE_COMBOBOX, VALUES_FOOTPATH,
                True, "No Validator",
                {
                    "default":    BASIC_INPUT_DICT.get(KEY_FOOTPATH),
                    "on_changed": "_on_footpath_changed",
                }),

            (KEY_SKEW_ANGLE, KEY_DISP_SKEW_ANGLE, TYPE_TEXTBOX, None,
                True, "Double Validator",
                {
                    "placeholder": f"{SKEW_ANGLE_MIN}–{SKEW_ANGLE_MAX}°",
                }),

            # ── Design Type ───────────────────────────────────────────────────
            # Placed above Additional Geometry: the mode decides what the
            # Additional Geometry button opens (bounds vs. fixed values).
            (KEY_SECTION_DESIGN_TYPE, "Design Type", TYPE_TITLE, None, True, "No Validator",
                {
                    "container": "superstructure",
                    "show_group_title": False,
                }),

            (KEY_DESIGN_MODE, "Design Type", TYPE_COMBOBOX, ["Optimized", "Custom"],
                True, "No Validator",
                {
                    "default":        BASIC_INPUT_DICT.get(KEY_DESIGN_MODE),
                    "on_changed":     "_on_design_mode_changed",
                    "trigger_on_init": True,
                    "required":      True,
                }),

            # ── Additional Geometry ───────────────────────────────────────────
            (KEY_SECTION_ADDITIONAL_GEOMETRY, None, TYPE_TITLE, None, True, "No Validator",
                {"container": "superstructure", "show_group_title": False}),

            (KEY_ADDITIONAL_GEOMETRY, "Additional Geometry", TYPE_BUTTON, None, True, "No Validator",
                {
                    "action":       "show_additional_inputs",
                    "button_label": "Modify Here",
                    # Label follows the Design Type: "Set Bounds" when Optimized
                    "button_label_by_mode": {
                        "controller": KEY_DESIGN_MODE,
                        "Optimized":  "Set Bounds",
                        "Custom":     "Modify Here",
                    },
                }),

            # ── Material Inputs ───────────────────────────────────────────────
            (KEY_SECTION_MATERIAL, DISP_TITLE_MATERIAL, TYPE_TITLE, None, True, "No Validator",
                {"container": "superstructure"}),

            (KEY_GIRDER, KEY_DISP_GIRDER, TYPE_COMBOBOX, steel_properties,
                True, "No Validator",
                {
                    "default":           BASIC_INPUT_DICT.get(KEY_GIRDER),
                    "is_material_field": True,
                    "member_type":       "Girder",
                }),

            (KEY_CROSS_BRACING, KEY_DISP_CROSS_BRACING, TYPE_COMBOBOX, steel_properties,
                True, "No Validator",
                {
                    "default":           BASIC_INPUT_DICT.get(KEY_CROSS_BRACING),
                    "is_material_field": True,
                    "member_type":       "Girder",
                }),

            (KEY_END_DIAPHRAGM, KEY_DISP_END_DIAPHRAGM, TYPE_COMBOBOX, steel_properties,
                True, "No Validator",
                {
                    "default":           BASIC_INPUT_DICT.get(KEY_END_DIAPHRAGM),
                    "is_material_field": True,
                    "member_type":       "Girder",
                }),

            (KEY_DECK_CONCRETE_GRADE_BASIC, KEY_DISP_DECK_CONCRETE_GRADE, TYPE_COMBOBOX,
                concrete_properties, True, "No Validator",
                {
                    "default":           BASIC_INPUT_DICT.get(KEY_DECK_CONCRETE_GRADE_BASIC),
                    "is_material_field": True,
                    "member_type":       "Deck",
                }),
        ]

    # ── Output field definitions ──────────────────────────────────────────────

    def output_values(self, flag=None):
        return [
            # ── Optimization (shown only when Design Type = Optimized) ───────
            # Read-only values, filled by OutputDock.set_optimization_results()
            # after an optimization run; "–" until then.
            (KEY_SECTION_OUTPUT_OPTIMIZATION, "Optimization",
                TYPE_TITLE, None, True, "No Validator",
                {"kind": "design", "design_mode": "Optimized"}),

            (KEY_OUT_OPT_TOTAL_COST, "Total cost (INR)",
                TYPE_TEXTBOX, "\u2013", True, "No Validator", {"group_title": "Optimum Design"}),
            (KEY_OUT_OPT_COST_PER_AREA, "Cost per m\u00b2 of deck (INR)",
                TYPE_TEXTBOX, "\u2013", True, "No Validator", {}),
            (KEY_OUT_OPT_CARBON, "Carbon (INR)",
                TYPE_TEXTBOX, "\u2013", True, "No Validator", {}),
            (KEY_OUT_OPT_STATUS, "Status",
                TYPE_TEXTBOX, "\u2013", True, "No Validator", {"indicator": True}),
            (KEY_OUT_OPT_MAX_DCR, "Max. DCR",
                TYPE_TEXTBOX, "\u2013", True, "No Validator", {}),
            (KEY_OUT_OPT_GOVERNING_CHECK, "Governing check",
                TYPE_TEXTBOX, "\u2013", True, "No Validator", {}),
            (KEY_OUT_OPT_REPAIRED, "Repaired",
                TYPE_TEXTBOX, "\u2013 (Yes / No, rounds used)", True, "No Validator", {"group_end": True}),

            (KEY_OUT_OPT_NO_OF_GIRDERS, "No. of girders",
                TYPE_TEXTBOX, "\u2013", True, "No Validator", {"group_title": "Optimum Layout"}),
            (KEY_OUT_OPT_GIRDER_SPACING, "Girder spacing (m)",
                TYPE_TEXTBOX, "\u2013", True, "No Validator", {}),
            (KEY_OUT_OPT_DECK_THICKNESS, "Deck thickness (mm)",
                TYPE_TEXTBOX, "\u2013", True, "No Validator", {}),
            (KEY_OUT_OPT_NO_OF_CROSS_FRAMES, "No. of cross-frames",
                TYPE_TEXTBOX, "\u2013", True, "No Validator", {}),
            (KEY_OUT_OPT_CROSS_FRAME_SPACING, "Cross-frame spacing (m)",
                TYPE_TEXTBOX, "\u2013", True, "No Validator", {}),
            (KEY_OUT_OPT_GIRDER_DEPTH, "Girder depth, D (mm)",
                TYPE_TEXTBOX, "\u2013", True, "No Validator", {}),
            (KEY_OUT_OPT_WEB_THICKNESS, "Web thickness, t<sub>w</sub> (mm)",
                TYPE_TEXTBOX, "\u2013", True, "No Validator", {}),
            (KEY_OUT_OPT_TOP_FLANGE, "Top flange, b<sub>f</sub> \u00d7 t<sub>f</sub> (mm)",
                TYPE_TEXTBOX, "\u2013", True, "No Validator", {}),
            (KEY_OUT_OPT_BOTTOM_FLANGE, "Bottom flange, b<sub>f</sub> \u00d7 t<sub>f</sub> (mm)",
                TYPE_TEXTBOX, "\u2013", True, "No Validator", {}),
            (KEY_OUT_OPT_STIFFENER_SPACING, "Stiffener spacing (mm)",
                TYPE_TEXTBOX, "\u2013", True, "No Validator", {}),
            (KEY_OUT_OPT_STIFFENER_THICKNESS, "Stiffener thickness (mm)",
                TYPE_TEXTBOX, "\u2013", True, "No Validator", {"group_end": True}),

            (KEY_OUT_OPT_LAYOUTS_ASSESSED, "Layouts assessed in Stage I",
                TYPE_TEXTBOX, "\u2013", True, "No Validator", {"group_title": "Search Summary"}),
            (KEY_OUT_OPT_ITERATIONS, "Iterations run",
                TYPE_TEXTBOX, "\u2013", True, "No Validator", {}),
            (KEY_OUT_OPT_FULL_ANALYSES, "Full analyses run",
                TYPE_TEXTBOX, "\u2013", True, "No Validator", {}),
            (KEY_OUT_OPT_RUN_TIME, "Run time (min)",
                TYPE_TEXTBOX, "\u2013", True, "No Validator", {}),
            (KEY_OUT_OPT_STOP_REASON, "Stop reason",
                TYPE_TEXTBOX, "\u2013", True, "No Validator", {}),
            (KEY_BTN_OPT_CONVERGENCE, "Convergence Plot",
                TYPE_ONLY_BUTTON, None, True, "No Validator",
                {"action": "open_optimization_convergence", "group_end": True}),

            (KEY_BTN_OPT_SUMMARY, "Optimization Summary",
                TYPE_ONLY_BUTTON, None, True, "No Validator",
                {"action": "open_optimization_summary", "group_title": "Actions"}),

            (KEY_BTN_OPT_APPLY_TO_INPUTS, "Apply to Inputs",
                TYPE_ONLY_BUTTON, None, True, "No Validator",
                {"action": "apply_optimum_to_inputs"}),

            (KEY_BTN_OPT_EXPORT, "Export Design",
                TYPE_ONLY_BUTTON, None, True, "No Validator",
                {"action": "export_optimum_design", "same_row": True}),

            (KEY_OUT_OPT_ACTIONS_NOTE,
                "Apply to Inputs loads the optimum into Custom design so it can be reviewed or edited. "
                "The Superstructure results below show the optimum design.",
                TYPE_NOTE, None, True, "No Validator", {"group_end": True}),

            # ── Superstructure ────────────────────────────────────────────────
            (KEY_SECTION_OUTPUT_SUPERSTRUCTURE, "Superstructure",
                TYPE_TITLE, None, True, "No Validator",
                {"kind": "design"}),

            # ─── Girder Analysis Results (contains Display Values) ─────────

            (KEY_ANALYSIS_MEMBER, "Member",
                TYPE_COMBOBOX, ["All"], True, "No Validator",
                {"group_title": "Girder Analysis Results"}),

            (KEY_ANALYSIS_LOAD_COMBINATION, "Load Case /\nCombination",
                TYPE_COMBOBOX, ["-"], True, "No Validator", {}),

            (KEY_ANALYSIS_FORCES, None,
                TYPE_RADIO_GRID,
                [["F<sub>x</sub>","V<sub>y</sub>","V<sub>z</sub>"],
                 ["T<sub>x</sub>","M<sub>y</sub>","M<sub>z</sub>"],
                 ["D<sub>x</sub>","D<sub>y</sub>","D<sub>z</sub>"]],
                True, "No Validator", {}),

            (KEY_ANALYSIS_DISPLAY_OPTIONS, None,
                TYPE_CHECKBOX_ROW, ["Max", "Min"],
                True, "No Validator",
                {"exclusive": False, "group_title": "Display Values"}),

            (KEY_ANALYSIS_DISPLAY_OPTIONS, None,
                TYPE_CHECKBOX_ROW, ["All   ", "Summary"],
                True, "No Validator",
                {"exclusive": False, "group_end": 2}),

            # (KEY_ANALYSIS_UTILIZATION, "Utilization Ratio",
            #     TYPE_CHECKBOX, None, True, "No Validator",
            #     {"group_end": 2}),             # closes the Display Options box

            # ─── Percentage Bars ─────────────────────────────────────────────

            (KEY_OUTPUT_DOCK_MEMBER_ID, "Member",
                TYPE_COMBOBOX, ["-"], True, "No Validator",
                {"group_title": "Girder Design"}),

            (KEY_OUTPUT_DOCK_LOAD_COMBINATION, "Load Case /\nCombination",
                TYPE_COMBOBOX, ["-"], True, "No Validator", {}),

            (KEY_UTIL_FLEXURE, "Strength Limit State (Flexure)",
                TYPE_PERCENT_BAR, 0.0, True, "No Validator", {}),

            (KEY_UTIL_SHEAR, "Strength Limit State (Shear)",
                TYPE_PERCENT_BAR, 0.0, True, "No Validator", {}),

            (KEY_UTIL_INTERACTION, "Interaction",
                TYPE_PERCENT_BAR, 0.0, True, "No Validator", {}),

            (KEY_UTIL_LTB, "Lateral Torsional Buckling",
                TYPE_PERCENT_BAR, 0.0, True, "No Validator", {}),

            (KEY_UTIL_LONG_TRANS_SHEAR, "Resistance to Longitudinal Shear",
                TYPE_PERCENT_BAR, 0.0, True, "No Validator", {}),

            (KEY_UTIL_FATIGUE, "Resistance to Fatigue",
                TYPE_PERCENT_BAR, 0.0, True, "No Validator", {}),

            (KEY_UTIL_STRESS_LIMITATION, "Stress Limitation",
                TYPE_PERCENT_BAR, 0.0, True, "No Validator", {}),

            (KEY_UTIL_DEFLECTION_CRACK, "Deflection",
                TYPE_PERCENT_BAR, 0.0, True, "No Validator", {}),

            (KEY_BTN_STEEL_DESIGN, "Analysis and Design Summary",
                TYPE_ONLY_BUTTON, None, True, "No Validator",
                {
                    "action": "open_steel_design",
                    "group_end": True
                }),

            # ─── Transverse Design ─────────────────────────────────────────

            (KEY_BTN_TRANSVERSE_DESIGN, "Design Summary",
                TYPE_ONLY_BUTTON, None, True, "No Validator",
                {
                    "action": "open_transverse_design",
                    "group_title": "Transverse Design",
                    "group_end": True
                }),

            # ─── Deck Design ─────────────────────────────────────────────

            (KEY_BTN_DECK_DESIGN, "Design Summary",
                TYPE_ONLY_BUTTON, None, True, "No Validator",
                {
                    "action": "open_deck_design",
                    "group_title": "Deck Design",
                    "group_end": True
                }),

            # ── Substructure ──────────────────────────────────────────────────
            (KEY_SECTION_OUTPUT_SUBSTRUCTURE, "Substructure",
                TYPE_TITLE, None, True, "No Validator",
                {"kind": "design"}),
        ]
    # ── Domain hooks ──────────────────────────────────────────────────────────

    def set_osdaglogger(self, key):
        pass
