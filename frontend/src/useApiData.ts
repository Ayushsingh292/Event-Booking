import { useCallback, useEffect, useState } from "react";

import { errorMessage } from "./api";
import { useAuth } from "./auth";

/**
 * Loads `path` as the logged-in user and reloads whenever it changes or
 * `reload()` is called. A response that arrives after a newer request is ignored.
 */
export function useApiData<T>(path: string) {
  const { request } = useAuth();
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState("");
  const [reloads, setReloads] = useState(0);

  const reload = useCallback(() => setReloads((count) => count + 1), []);

  useEffect(() => {
    let current = true;
    request<T>(path)
      .then((result) => {
        if (!current) return;
        setData(result);
        setError("");
      })
      .catch((failure) => {
        if (current) setError(errorMessage(failure));
      });
    return () => {
      current = false;
    };
  }, [path, reloads, request]);

  return { data, setData, error, reload };
}
