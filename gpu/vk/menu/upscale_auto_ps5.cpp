// (PS5) The Insert menu's Auto resolution row, in the Graphics tab after Dynamic resolution: the Render resolution by the
// GPU's load, FSR's Quality, Balanced and Performance a step at a time (upscale_gov.h; vk_menu.cpp menu_upscale_gov_tick
// moves the Render resolution row, which shows the stop it is at). The Upscaler row's own Auto is a stop of that row
// (vk_menu.cpp set_row). The console alone: a file of its own, so the other platforms' rows are as they were.
#ifdef __PROSPERO__
#include "menu_module.h"

#include "upscaler_rows.h"
#include "vk_menu.h"

#include <string>

namespace mkwvk {

namespace {
MODULE_HINTS(hn_mode_auto, 0,
             "Off: the Render resolution is the one chosen below, or the game's dynamic one.",
             "Quality, Balanced or Performance by the GPU's load: a step down while the GPU holds the frame rate, back up when "
             "it has time to spare. The Render resolution row shows where it is.")
} // namespace

MENU_MODULE(upscale_auto_ps5) {
    menu::tab("graphics")
        .row({.key = "console_preset_ps5",
              .label = "PS5 preset",
              .help = "Sets the rows as measured on a PS5: 1280x720 with the handheld profile, the upscaler by the load from FSR 4, "
                      "Sharpness 100%, frame generation 2x, grass at 4x. The output's size and the profile apply after a restart.",
              .kind = menu::Kind::Action,
              .choices = {"Apply", "Applied"},
              .text = MENU_HOOK([](int) { return std::string(console_preset_applied == 1 ? "Applied" : "Apply"); }),
              .on_activate = MENU_HOOK([] { console_preset_apply(1); })},
             menu::before("quality_preset").order(10))
        .row({.key = "console_preset_pro",
              .label = "PS5 Pro preset",
              .help = "Sets the rows as measured on a PS5 Pro: 3200x1800 docked, FSR 3.1 with the game's dynamic resolution, "
                      "Sharpness 70%, frame generation 2x. The output's size and the profile apply after a restart.",
              .kind = menu::Kind::Action,
              .choices = {"Apply", "Applied"},
              .text = MENU_HOOK([](int) { return std::string(console_preset_applied == 2 ? "Applied" : "Apply"); }),
              .on_activate = MENU_HOOK([] { console_preset_apply(2); })},
             menu::before("quality_preset").order(20))
        .row({.key = "mode_auto",
              .label = "Auto resolution (by the load)",
              .help = "Lets the GPU's load choose between Quality, Balanced and Performance.",
              .kind = menu::Kind::Toggle,
              .value = &opts.mode_auto,
              .lo = 0, .hi = 1,
              .hint = hn_mode_auto,
              .on_change = MENU_HOOK([](int v) {
                  // (a steady size for the steps to start from: the game's dynamic one is the other row's)
                  if (v && !upscaler_rows::percent(opts.resolution)) opts.resolution = 3;
              }),
              .unsaved = true},   // (vk_menu.cpp save() writes mode_auto= beside upscaler_auto=)
             menu::after("handheld_profile").order(36));
}

} // namespace mkwvk
#endif
