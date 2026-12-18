import { useState } from "react";
import AutocompleteInput from "./AutocompleteInput";

function getDefaultLocalDateTime() {
  const now = new Date();
  now.setMinutes(now.getMinutes() - now.getTimezoneOffset());
  return now.toISOString().slice(0, 16);
}

export default function RouteForm({ onSubmit, loading }) {
  const [origin, setOrigin] = useState("Dallas, TX");
  const [destination, setDestination] = useState("Denver, CO");
  const [departureLocal, setDepartureLocal] = useState(getDefaultLocalDateTime);
  const [loadWeight, setLoadWeight] = useState("42000");
  const [intervalMiles, setIntervalMiles] = useState("25");
  const [validationError, setValidationError] = useState("");

  function handleSubmit(e) {
    e.preventDefault();
    setValidationError("");

    const weight = Number(loadWeight);
    if (!origin.trim() || !destination.trim()) {
      setValidationError("Origin and destination are required.");
      return;
    }
    if (!Number.isFinite(weight) || weight <= 0) {
      setValidationError("Load weight must be greater than 0 lb.");
      return;
    }
    const parsedDate = new Date(departureLocal);
    if (Number.isNaN(parsedDate.getTime())) {
      setValidationError("Please enter a valid departure date and time.");
      return;
    }

    onSubmit({
      origin: origin.trim(),
      destination: destination.trim(),
      departure_time: parsedDate.toISOString(),
      load_weight_lb: weight,
      interval_miles: Number(intervalMiles),
    });
  }

  return (
    <form className="route-form" onSubmit={handleSubmit}>
      <AutocompleteInput
        id="origin-input"
        label="Origin"
        value={origin}
        onChange={setOrigin}
        placeholder="e.g., Dallas, TX"
      />
      <AutocompleteInput
        id="destination-input"
        label="Destination"
        value={destination}
        onChange={setDestination}
        placeholder="e.g., Denver, CO"
      />
      <div className="form-group">
        <label htmlFor="departure-input">Departure (Local Time)</label>
        <input
          id="departure-input"
          type="datetime-local"
          value={departureLocal}
          onChange={(e) => setDepartureLocal(e.target.value)}
          required
        />
      </div>
      <div className="form-row">
        <div className="form-group">
          <label htmlFor="weight-input">Load Weight (lb)</label>
          <input
            id="weight-input"
            type="number"
            min="1"
            step="100"
            value={loadWeight}
            onChange={(e) => setLoadWeight(e.target.value)}
            required
          />
        </div>
        <div className="form-group">
          <label htmlFor="interval-select">Checkpoint Interval</label>
          <select
            id="interval-select"
            value={intervalMiles}
            onChange={(e) => setIntervalMiles(e.target.value)}
          >
            <option value="10">10 miles</option>
            <option value="25">25 miles</option>
            <option value="50">50 miles</option>
          </select>
        </div>
      </div>

      {validationError && <div className="error-banner">{validationError}</div>}

      <button type="submit" className="submit-btn" disabled={loading}>
        {loading ? "Planning Routes..." : "Find Safest Route"}
      </button>
    </form>
  );
}
