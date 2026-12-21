(async function () {
arguments[0]({ evaluate(source) { return eval(source); } });
const fixed=source.replace(old,`        return (
            super().available
            and self.hass.data[DOMAIN][self.config_id].get(
                DATA_KEY_WRITE_PENDING, 0
            ) == 0
            and remote_control_enabled(self.coordinator.data)
        )`); await gh.clipboard.writeText(fixed); await ed.press("Meta+V"); await gh.playwright.getByRole("button",{name:"Commit changes..."}).click(); await nodeRepl.write((await gh.playwright.domSnapshot()).split("- dialog").slice(-1)[0].slice(0,8000));
})
