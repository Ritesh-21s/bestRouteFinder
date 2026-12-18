import { useEffect, useState } from "react";
import { geocodePlaces } from "../api/client";

export default function AutocompleteInput({
  id,
  label,
  value,
  onChange,
  placeholder,
}) {
  const [suggestions, setSuggestions] = useState([]);
  const [open, setOpen] = useState(false);

  useEffect(() => {
    const trimmed = value.trim();
    if (trimmed.length < 2) {
      setSuggestions([]);
      return;
    }
    const timer = setTimeout(async () => {
      try {
        const results = await geocodePlaces(trimmed);
        setSuggestions(results);
      } catch {
        setSuggestions([]);
      }
    }, 250);
    return () => clearTimeout(timer);
  }, [value]);

  return (
    <div className="form-group">
      <label htmlFor={id}>{label}</label>
      <input
        id={id}
        type="text"
        value={value}
        placeholder={placeholder}
        onChange={(e) => {
          onChange(e.target.value);
          setOpen(true);
        }}
        onBlur={() => setTimeout(() => setOpen(false), 180)}
        autoComplete="off"
        required
      />
      {open && suggestions.length > 0 && (
        <ul className="autocomplete-list">
          {suggestions.map((item) => (
            <li
              key={item.id || item.place_name}
              onMouseDown={() => {
                onChange(item.place_name);
                setOpen(false);
              }}
            >
              {item.place_name}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
