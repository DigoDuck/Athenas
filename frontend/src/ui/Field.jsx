import { useId } from "react";

import Icon from "./Icon.jsx";

// Label always above the control; the placeholder never replaces it.
// `error` turns the border red and adds an icon and a message, so state never depends on color.
function useFieldIds(error, help, status) {
  const id = useId();
  const helpId = help ? `${id}-help` : undefined;
  const errorId = error ? `${id}-error` : undefined;
  const statusId = status ? `${id}-status` : undefined;
  const describedBy = [errorId, helpId, statusId].filter(Boolean).join(" ") || undefined;
  return { id, helpId, errorId, statusId, describedBy };
}

function FieldShell({ ids, label, required, help, error, status, children }) {
  return (
    <div className="ui-field" data-invalid={error ? "true" : undefined}>
      <label className="ui-field__label" htmlFor={ids.id}>
        {label}
        {required && <span className="ui-field__required"> (obrigatório)</span>}
      </label>
      {children}
      {error && (
        <p className="ui-field__error" id={ids.errorId}>
          <Icon name="alert-circle" />
          {error}
        </p>
      )}
      {help && (
        <p className="ui-field__help" id={ids.helpId}>
          {help}
        </p>
      )}
      {status && (
        <p className="ui-field__status" id={ids.statusId} role="status">
          {status}
        </p>
      )}
    </div>
  );
}

export function TextField({ label, help, error, required, className = "", ...rest }) {
  const ids = useFieldIds(error, help);
  return (
    <FieldShell ids={ids} label={label} required={required} help={help} error={error}>
      <input
        id={ids.id}
        className={`ui-input ${className}`.trim()}
        required={required}
        aria-invalid={error ? true : undefined}
        aria-describedby={ids.describedBy}
        {...rest}
      />
    </FieldShell>
  );
}

// A short whole number with − and + beside it. `onChange` receives the text typed, so an empty field
// stays empty. `jump` is what a button adds, landing on its multiples; the arrow keys go one by one,
// which is why the buttons stay out of the tab order.
export function NumberField({ label, help, error, unit, min, max, jump = 1, value, onChange, disabled, ...rest }) {
  const ids = useFieldIds(error, help);
  const number = Number(value);
  const step = (direction) => {
    const next = direction > 0 ? Math.floor(number / jump) + 1 : Math.ceil(number / jump) - 1;
    onChange(String(Math.min(Math.max(next * jump, min), max)));
  };
  const button = (direction, icon, name) => (
    <button
      type="button"
      className="ui-number__step"
      tabIndex={-1}
      aria-label={`${name} ${label}`}
      disabled={disabled || (value !== "" && (direction > 0 ? number >= max : number <= min))}
      onClick={() => step(direction)}
    >
      <Icon name={icon} />
    </button>
  );
  return (
    <FieldShell ids={ids} label={label} help={help} error={error}>
      <span className="ui-number">
        {button(-1, "minus", "Diminuir")}
        <span className="ui-number__value">
          <input
            id={ids.id}
            className="ui-number__input"
            type="number"
            inputMode="numeric"
            min={min}
            max={max}
            step={1}
            value={value}
            disabled={disabled}
            aria-invalid={error ? true : undefined}
            aria-describedby={ids.describedBy}
            onChange={(e) => onChange(e.target.value)}
            {...rest}
          />
          {unit && <span aria-hidden="true">{unit}</span>}
        </span>
        {button(1, "plus", "Aumentar")}
      </span>
    </FieldShell>
  );
}

// Long answers. `status` shows the draft state, such as "Rascunho salvo às 14:32".
export function TextArea({ label, help, error, status, required, rows = 6, className = "", ...rest }) {
  const ids = useFieldIds(error, help, status);
  return (
    <FieldShell ids={ids} label={label} required={required} help={help} error={error} status={status}>
      <textarea
        id={ids.id}
        rows={rows}
        className={`ui-input ui-input--area ${className}`.trim()}
        required={required}
        aria-invalid={error ? true : undefined}
        aria-describedby={ids.describedBy}
        {...rest}
      />
    </FieldShell>
  );
}

// Native select, styled like the other controls. options: [{ value, label }].
// `placeholder` adds an empty first option, such as "Escolha um conceito".
export function Select({ label, help, error, required, options, placeholder, className = "", ...rest }) {
  const ids = useFieldIds(error, help);
  return (
    <FieldShell ids={ids} label={label} required={required} help={help} error={error}>
      <span className="ui-select">
        <select
          id={ids.id}
          className={`ui-input ui-select__control ${className}`.trim()}
          required={required}
          aria-invalid={error ? true : undefined}
          aria-describedby={ids.describedBy}
          {...rest}
        >
          {placeholder !== undefined && <option value="">{placeholder}</option>}
          {options.map((option) => (
            <option key={option.value} value={option.value}>
              {option.label}
            </option>
          ))}
        </select>
        <Icon name="chevron-down" className="ui-select__icon" />
      </span>
    </FieldShell>
  );
}
