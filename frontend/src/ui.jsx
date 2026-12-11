import { useCallback, useEffect, useState } from "react";
import { api } from "./api";

/** Load data from the API and expose a reload function. */
export function useApi(path) {
  const [state, setState] = useState({ data: null, error: "" });
  const [version, setVersion] = useState(0);
  useEffect(() => {
    if (!path) return;
    let current = true; // ignore answers to an older search
    api(path)
      .then((data) => current && setState({ data, error: "" }))
      .catch((e) => current && setState({ data: null, error: e.message }));
    return () => { current = false; };
  }, [path, version]);
  const reload = useCallback(() => setVersion((v) => v + 1), []);
  return { ...state, reload };
}

export const Message = ({ error, ok }) =>
  error ? <p className="msg error" role="alert">{error}</p> : ok ? <p className="msg ok" role="status">{ok}</p> : null;

export const Img = ({ src, alt }) => (
  <img className="thumb" src={src || "/images/generic.svg"} alt={alt}
       onError={(e) => { e.currentTarget.onerror = null; e.currentTarget.src = "/images/generic.svg"; }} />
);

export const Status = ({ value }) => <span className={`tag ${value.replace(" ", "-")}`}>{value}</span>;
