import { useRef } from "react";

import { Button, Select, Stack, TextField } from "../ui/index.js";

// Configurações, "Seu dia" (spec 3.3, DECISIONS.md D-083): the zone in use and the hour the day turns.

// The name this browser gives a zone. Some still say "Asia/Calcutta" where the server keeps
// "Asia/Kolkata", and the two have to read as the same zone.
function named(zone) {
  try {
    return new Intl.DateTimeFormat(undefined, { timeZone: zone }).resolvedOptions().timeZone;
  } catch {
    return zone;
  }
}

const device = Intl.DateTimeFormat().resolvedOptions().timeZone;
// A device on plain GMT is reported as "+00:00", which is not a zone's name.
const DEVICE_ZONE = device === "+00:00" ? "UTC" : device;
const HOURS = ["meia-noite", "1h", "2h", "3h", "4h", "5h", "6h"].map((label, hour) => ({
  value: String(hour),
  label,
}));

export default function SettingsDay({ form, errors, change }) {
  const zone = useRef(null);
  return (
    <fieldset className="settings__group">
      <legend className="t-section-title">Seu dia</legend>
      <p className="t-meta">
        É por ele que o Athenas conta as revisões e os cartões novos de hoje, e os dias sem estudo
        que levam a uma volta mais leve, com até 5 revisões.
      </p>
      <Stack gap={3}>
        <TextField
          ref={zone}
          label="Fuso horário"
          className="settings__zone"
          error={errors.timezone}
          readOnly
          value={form.timezone}
        />
        {DEVICE_ZONE && named(DEVICE_ZONE) !== named(form.timezone) && (
          <>
            <p className="t-meta">Este aparelho está em outro fuso: {DEVICE_ZONE}.</p>
            <div>
              <Button
                variant="secondary"
                onClick={() => {
                  change("timezone", DEVICE_ZONE);
                  // The button leaves with the change, so the focus goes to what it changed.
                  zone.current?.focus();
                }}
              >
                Usar o fuso deste aparelho
              </Button>
            </div>
          </>
        )}
      </Stack>
      <Select
        label="O dia vira às"
        help="Antes dessa hora, o que você estuda ainda conta no dia anterior."
        error={errors.day_start_hour}
        options={HOURS}
        value={form.day_start_hour}
        onChange={(e) => change("day_start_hour", e.target.value)}
      />
    </fieldset>
  );
}
