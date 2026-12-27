//! Keep the editor's native contrast colors across panels, popups and text controls.
use eframe::egui::{self, RichText, Ui, Widget};

#[cfg(any(windows, test))]
use egui::{Color32, Stroke, Theme, Visuals};

#[cfg(any(windows, test))]
#[derive(Clone, Copy, PartialEq, Eq)]
pub(crate) struct Palette {
    pub(crate) window: Color32,
    pub(crate) text: Color32,
    pub(crate) highlight: Color32,
    pub(crate) highlight_text: Color32,
    pub(crate) button: Color32,
    pub(crate) button_text: Color32,
    pub(crate) disabled_text: Color32,
    pub(crate) link: Color32,
}

#[cfg(any(windows, test))]
impl From<crate::platform::SystemColors> for Palette {
    fn from(colors: crate::platform::SystemColors) -> Self {
        let rgb = |value: u32| {
            let [r, g, b, _] = value.to_le_bytes();
            Color32::from_rgb(r, g, b)
        };
        Self {
            window: rgb(colors.window),
            text: rgb(colors.text),
            highlight: rgb(colors.highlight),
            highlight_text: rgb(colors.highlight_text),
            button: rgb(colors.button),
            button_text: rgb(colors.button_text),
            disabled_text: rgb(colors.disabled_text),
            link: rgb(colors.link),
        }
    }
}

#[cfg(any(windows, test))]
impl Palette {
    // Based on the audited Windows projection in tools/rust-qa/gui/src/windows_style.rs.
    fn project(self, v: &mut Visuals) {
        v.override_text_color = None;
        v.panel_fill = self.window;
        v.window_fill = self.window;
        v.extreme_bg_color = self.window;
        v.faint_bg_color = self.window;
        v.code_bg_color = self.window;
        v.text_edit_bg_color = Some(self.window);
        v.window_stroke.color = self.text;
        v.window_highlight_topmost = false;
        v.warn_fg_color = self.text;
        v.error_fg_color = self.text;
        v.text_cursor.stroke.color = self.text;
        v.ime_composition.active_underline_stroke.color = self.text;
        v.ime_composition.inactive_underline_stroke.color = self.text;
        v.selection.bg_fill = self.highlight;
        v.selection.stroke = Stroke::new(2.0, self.highlight_text);
        v.weak_text_color = Some(self.disabled_text);
        v.hyperlink_color = self.link;
        v.disabled_alpha = 1.0;
        for (widget, fill, ink, width) in [
            (&mut v.widgets.noninteractive, self.window, self.text, 1.0),
            (&mut v.widgets.inactive, self.button, self.button_text, 1.0),
            (
                &mut v.widgets.hovered,
                self.highlight,
                self.highlight_text,
                2.0,
            ),
            (
                &mut v.widgets.active,
                self.highlight,
                self.highlight_text,
                2.0,
            ),
            (
                &mut v.widgets.open,
                self.highlight,
                self.highlight_text,
                2.0,
            ),
        ] {
            widget.bg_fill = fill;
            widget.weak_bg_fill = fill;
            widget.bg_stroke = Stroke::new(width, ink);
            widget.fg_stroke.color = ink;
        }
    }
}

#[cfg(any(windows, test))]
fn palette(ui: &Ui) -> Option<Palette> {
    ui.data(|data| data.get_temp(egui::Id::unique("windows-contrast")))
}

#[cfg(any(windows, test))]
#[derive(Default)]
pub(crate) struct Contrast {
    current: Option<Palette>,
    ordinary: Option<[Visuals; 2]>,
}

#[cfg(any(windows, test))]
impl Contrast {
    fn update(&mut self, ui: &mut Ui, current: Option<Palette>) {
        if self.current == current {
            return;
        }
        self.current = current;
        let ctx = ui.ctx();
        let themes = [Theme::Light, Theme::Dark];
        let id = egui::Id::unique("windows-contrast");
        if let Some(colors) = current {
            let ordinary = self
                .ordinary
                .get_or_insert_with(|| themes.map(|t| ctx.style_of(t).visuals.clone()));
            for (theme, base) in themes.into_iter().zip(ordinary.iter()) {
                let mut visuals = base.clone();
                colors.project(&mut visuals);
                ctx.set_visuals_of(theme, visuals);
            }
            ctx.data_mut(|d| d.insert_temp(id, colors));
        } else if let Some(ordinary) = self.ordinary.take() {
            for (theme, visuals) in themes.into_iter().zip(ordinary) {
                ctx.set_visuals_of(theme, visuals);
            }
            ctx.data_mut(|d| d.remove::<Palette>(id));
        }
        // The root for this pass already exists. Popups and modal windows use the context style.
        ui.set_style(ctx.global_style());
    }
}

#[cfg(windows)]
impl egui::Plugin for Contrast {
    fn debug_name(&self) -> &'static str {
        "Windows contrast colors"
    }
    fn on_begin_pass(&mut self, ui: &mut Ui) {
        self.update(
            ui,
            crate::platform_windows::appearance::current().map(Palette::from),
        );
    }
}

// Egui 0.37 uses the inactive button ink for edits and opacity for disabled controls.
// Preserve all widget IDs, events and layout while applying the native color for each role.
pub(crate) trait EditorUi {
    fn number_edit(&mut self, value: egui::DragValue<'_>) -> egui::Response;
    fn text_edit(&mut self, edit: egui::TextEdit<'_>) -> egui::Response;
    fn available(&mut self, enabled: bool, widget: impl Widget) -> egui::Response;
    fn available_ui<R>(
        &mut self,
        enabled: bool,
        contents: impl FnOnce(&mut Ui) -> R,
    ) -> egui::InnerResponse<R>;
    fn check(&mut self, enabled: bool, value: &mut bool, label: &str) -> egui::Response;
    fn option(&mut self, selected: bool, label: &str) -> egui::Response;
    fn choose<T: PartialEq>(&mut self, current: &mut T, value: T, label: &str) -> egui::Response {
        let mut response = self.option(*current == value, label);
        if response.clicked() && *current != value {
            *current = value;
            response.mark_changed();
        }
        response
    }
    fn strong_label(&mut self, text: impl Into<RichText>) -> egui::Response;
}

impl EditorUi for Ui {
    fn number_edit(&mut self, value: egui::DragValue<'_>) -> egui::Response {
        #[cfg(any(windows, test))]
        if self.is_enabled()
            && let Some(p) = palette(self)
        {
            // DragValue retains the next automatic ID when it switches from button to TextEdit.
            let id = self.next_auto_id();
            if self.memory(|m| m.has_focus(id)) {
                let original = self.visuals().override_text_color;
                self.visuals_mut().override_text_color = Some(p.text);
                let response = self.add(value);
                self.visuals_mut().override_text_color = original;
                return response;
            }
        }
        self.add(value)
    }
    fn text_edit(&mut self, edit: egui::TextEdit<'_>) -> egui::Response {
        #[cfg(any(windows, test))]
        if let Some(p) = palette(self) {
            return self.add(edit.text_color(if self.is_enabled() {
                p.text
            } else {
                p.disabled_text
            }));
        }
        self.add(edit)
    }
    fn available(&mut self, enabled: bool, widget: impl Widget) -> egui::Response {
        self.add_enabled(enabled, |ui: &mut Ui| {
            #[cfg(any(windows, test))]
            if !ui.is_enabled()
                && let Some(p) = palette(ui)
            {
                let original = ui.style().clone();
                disabled(ui.visuals_mut(), p);
                let result = widget.ui(ui);
                ui.set_style(original);
                return result;
            }
            widget.ui(ui)
        })
    }
    fn available_ui<R>(
        &mut self,
        enabled: bool,
        contents: impl FnOnce(&mut Ui) -> R,
    ) -> egui::InnerResponse<R> {
        self.add_enabled_ui(enabled, |ui| {
            #[cfg(any(windows, test))]
            if !ui.is_enabled()
                && let Some(p) = palette(ui)
            {
                disabled(ui.visuals_mut(), p);
            }
            contents(ui)
        })
    }
    fn check(&mut self, enabled: bool, value: &mut bool, label: &str) -> egui::Response {
        #[cfg(any(windows, test))]
        if let Some(p) = palette(self) {
            // The caption is painted on the window, the checkmark on the button face.
            let ink = if enabled && self.is_enabled() {
                p.text
            } else {
                p.disabled_text
            };
            return self.available(
                enabled,
                egui::Checkbox::new(value, RichText::new(label).color(ink)),
            );
        }
        self.add_enabled(enabled, egui::Checkbox::new(value, label))
    }
    fn option(&mut self, selected: bool, label: &str) -> egui::Response {
        #[cfg(any(windows, test))]
        if palette(self).is_some() {
            // Unselected tabs otherwise paint button ink directly onto the window color.
            return self.add(egui::Button::selectable(selected, label).frame_when_inactive(true));
        }
        self.selectable_label(selected, label)
    }
    fn strong_label(&mut self, text: impl Into<RichText>) -> egui::Response {
        #[cfg(any(windows, test))]
        if let Some(p) = palette(self) {
            let ink = if self.is_enabled() {
                p.text
            } else {
                p.disabled_text
            };
            return self.strong(text.into().color(ink));
        }
        self.strong(text)
    }
}

#[cfg(any(windows, test))]
fn disabled(v: &mut Visuals, p: Palette) {
    v.override_text_color = Some(p.disabled_text);
    for state in [
        &mut v.widgets.noninteractive,
        &mut v.widgets.inactive,
        &mut v.widgets.hovered,
        &mut v.widgets.active,
        &mut v.widgets.open,
    ] {
        state.fg_stroke.color = p.disabled_text;
        state.bg_stroke.color = p.disabled_text;
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use egui::{Button, Context, FontData, FontDefinitions, FontFamily, TextEdit, epaint};
    use std::{collections::HashSet, sync::Arc};

    const COLORS: Palette = Palette {
        window: Color32::from_rgb(35, 28, 17),
        text: Color32::from_rgb(233, 239, 215),
        button: Color32::from_rgb(23, 50, 35),
        button_text: Color32::from_rgb(245, 220, 199),
        highlight: Color32::from_rgb(39, 67, 139),
        highlight_text: Color32::from_rgb(221, 247, 234),
        disabled_text: Color32::from_rgb(150, 178, 179),
        link: Color32::from_rgb(105, 212, 240),
    };

    #[test]
    fn windows_colorrefs_preserve_roles_and_ignore_reserved_byte() {
        let native = crate::platform::SystemColors {
            window: 0xff11_1c23,
            text: 0x00d7_efe9,
            button: 0x0023_3217,
            button_text: 0x00c7_dcf5,
            highlight: 0x008b_4327,
            highlight_text: 0x00ea_f7dd,
            disabled_text: 0x00b3_b296,
            link: 0x00f0_d469,
        };
        assert!(Palette::from(native) == COLORS);
    }

    fn context() -> Context {
        let ctx = Context::default();
        let mut fonts = FontDefinitions::empty();
        fonts.font_data.insert(
            "sample".into(),
            Arc::new(FontData::from_static(include_bytes!(
                "../../assets/fonts/NotoSans-Regular.ttf"
            ))),
        );
        for family in [FontFamily::Proportional, FontFamily::Monospace] {
            fonts.families.insert(family, vec!["sample".into()]);
        }
        ctx.set_fonts(fonts);
        ctx
    }

    #[test]
    fn live_palette_changes_reach_popups_and_restore_both_ordinary_themes() {
        let ctx = context();
        let themes = [Theme::Light, Theme::Dark];
        let ordinary = themes.map(|t| ctx.style_of(t).visuals.clone());
        let mut state = Contrast::default();
        for current in [
            Some(COLORS),
            Some(Palette {
                highlight: Color32::RED,
                ..COLORS
            }),
            None,
        ] {
            ctx.run_ui(Default::default(), |ui| {
                state.update(ui, current);
                egui::Window::new("Session log").show(ui.ctx(), |popup| {
                    for v in [ui.visuals(), popup.visuals()] {
                        if let Some(p) = current {
                            assert_eq!(v.window_fill, p.window);
                            assert_eq!(v.widgets.hovered.bg_fill, p.highlight);
                            assert_eq!(v.widgets.hovered.fg_stroke.color, p.highlight_text);
                            assert_eq!(v.selection.bg_fill, p.highlight);
                            assert_eq!(v.hyperlink_color, p.link);
                        } else {
                            assert_eq!(v, &ordinary[usize::from(ui.ctx().theme() == Theme::Dark)]);
                        }
                    }
                });
            })
            .drop_without_applying_deltas();
        }
        for (t, original) in themes.into_iter().zip(ordinary) {
            assert_eq!(ctx.style_of(t).visuals, original);
        }
    }

    fn mesh_colors(
        ctx: &Context,
        input: egui::RawInput,
        draw: impl FnMut(&mut Ui),
    ) -> (HashSet<Color32>, HashSet<Color32>) {
        let mut frame = ctx.run_ui(input, draw);
        frame.textures_delta.clear();
        let mut glyphs = HashSet::new();
        let mut fills = HashSet::new();
        for primitive in ctx.tessellate(frame.shapes, frame.pixels_per_point) {
            if let epaint::Primitive::Mesh(mesh) = primitive.primitive {
                for v in mesh.vertices {
                    if v.uv == epaint::WHITE_UV {
                        fills.insert(v.color);
                    } else {
                        glyphs.insert(v.color);
                    }
                }
            }
        }
        (glyphs, fills)
    }

    #[test]
    fn editor_controls_render_window_button_disabled_and_selected_glyphs() {
        let ctx = context();
        let mut state = Contrast::default();
        let id = egui::Id::unique("selected-field");
        let mut text = "Folder".to_owned();
        let mut draw = |ui: &mut Ui| {
            state.update(ui, Some(COLORS));
            egui::CentralPanel::default().show(ui, |ui| {
                ui.label("Window");
                ui.strong_label("Caption");
                ui.text_edit(TextEdit::singleline(&mut text).id(id));
                ui.available(true, Button::new("Button"));
                ui.available(false, Button::new("Disabled"));
                ui.option(true, "Selected tab");
            });
        };
        let (glyphs, fills) = mesh_colors(&ctx, Default::default(), &mut draw);
        for ink in [
            COLORS.text,
            COLORS.button_text,
            COLORS.disabled_text,
            COLORS.highlight_text,
        ] {
            assert!(
                glyphs.contains(&ink),
                "Expected {ink:?} in rendered glyphs: {glyphs:?}"
            );
        }
        for fill in [COLORS.window, COLORS.button, COLORS.highlight] {
            assert!(fills.contains(&fill));
        }
        ctx.memory_mut(|m| m.request_focus(id));
        let mut edit = TextEdit::load_state(&ctx, id).unwrap();
        edit.cursor
            .set_char_range(Some(egui::text::CCursorRange::two(
                egui::text::CCursor::new(0),
                egui::text::CCursor::new(text.chars().count()),
            )));
        edit.store(&ctx, id);
        let (glyphs, fills) = mesh_colors(&ctx, Default::default(), |ui| {
            ui.text_edit(TextEdit::singleline(&mut text).id(id));
        });
        assert!(
            glyphs.contains(&COLORS.highlight_text),
            "Selection glyphs: {glyphs:?}"
        );
        assert!(fills.contains(&COLORS.highlight));
    }
    #[test]
    fn numeric_editor_switches_from_button_ink_to_window_ink_on_keyboard_focus() {
        let ctx = context();
        let mut state = Contrast::default();
        let mut value = 123;
        let mut id = egui::Id::NULL;
        let (glyphs, fills) = mesh_colors(&ctx, Default::default(), |ui| {
            state.update(ui, Some(COLORS));
            id = ui.number_edit(egui::DragValue::new(&mut value)).id;
        });
        assert!(glyphs.contains(&COLORS.button_text) && fills.contains(&COLORS.button));
        ctx.memory_mut(|m| m.request_focus(id));
        let (glyphs, fills) = mesh_colors(&ctx, Default::default(), |ui| {
            assert_eq!(ui.number_edit(egui::DragValue::new(&mut value)).id, id);
        });
        assert!(
            glyphs.contains(&COLORS.text),
            "Numeric edit glyphs: {glyphs:?}"
        );
        assert!(fills.contains(&COLORS.window));
    }
    #[test]
    fn hover_repaints_the_button_face_and_its_glyphs_in_the_highlight_pair() {
        let ctx = context();
        let mut state = Contrast::default();
        let at = std::cell::Cell::new(egui::Pos2::ZERO);
        let mut draw = |ui: &mut Ui| {
            state.update(ui, Some(COLORS));
            at.set(ui.button("Check").rect.center());
        };
        let (ordinary, fills) = mesh_colors(&ctx, Default::default(), &mut draw);
        assert!(ordinary.contains(&COLORS.button_text) && fills.contains(&COLORS.button));
        let hover = egui::RawInput {
            events: vec![egui::Event::PointerMoved(at.get())],
            ..Default::default()
        };
        mesh_colors(&ctx, hover, &mut draw);
        let (hovered, fills) = mesh_colors(&ctx, Default::default(), draw);
        assert!(
            hovered.contains(&COLORS.highlight_text),
            "Hovered glyphs: {hovered:?}"
        );
        assert!(fills.contains(&COLORS.highlight));
    }
}
