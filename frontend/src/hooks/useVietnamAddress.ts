import { useEffect, useState } from "react";

export interface VnLocation {
  code: string;
  name: string;
}

interface RawLocationItem {
  province_code?: string | number;
  ward_code?: string | number;
  code?: string | number;
  id?: string | number;
  name?: string;
  province_name?: string;
  ward_name?: string;
  full_name?: string;
}

const API_BASE = "https://34tinhthanh.com/api";

function readCache(key: string): VnLocation[] | null {
  try {
    const raw = localStorage.getItem(key);
    if (!raw) return null;
    const parsed = JSON.parse(raw);
    return Array.isArray(parsed) && parsed.length > 0
      ? (parsed as VnLocation[])
      : null;
  } catch {
    return null;
  }
}

function writeCache(key: string, data: VnLocation[]) {
  if (data.length === 0) return;
  try {
    localStorage.setItem(key, JSON.stringify(data));
  } catch {
    // Ignore storage quota errors
  }
}

function extractArray(payload: unknown): RawLocationItem[] {
  if (Array.isArray(payload)) return payload as RawLocationItem[];
  if (payload && typeof payload === "object") {
    const obj = payload as Record<string, unknown>;
    for (const key of ["data", "wards", "provinces", "items", "results"]) {
      if (Array.isArray(obj[key])) {
        return obj[key] as RawLocationItem[];
      }
    }
  }
  return [];
}

function normalizeLocations(
  items: RawLocationItem[],
  type: "province" | "ward"
): VnLocation[] {
  return items
    .map((item) => {
      const rawCode =
        type === "province"
          ? item.province_code ?? item.code ?? item.id
          : item.ward_code ?? item.code ?? item.id;
      const rawName =
        type === "province"
          ? item.province_name ?? item.name ?? item.full_name
          : item.ward_name ?? item.name ?? item.full_name;

      const name = rawName?.trim() ?? "";
      const code =
        rawCode !== undefined && rawCode !== null && String(rawCode).trim() !== ""
          ? String(rawCode).trim()
          : name;

      return { code, name };
    })
    .filter((item) => item.name !== "");
}

async function fetchWardsWithFallback(provinceCode: string): Promise<VnLocation[]> {
  const encoded = encodeURIComponent(provinceCode);
  const endpoints = [
    `${API_BASE}/wards?province_code=${encoded}`,
    `${API_BASE}/provinces/${encoded}/wards`,
  ];

  for (const url of endpoints) {
    try {
      const res = await fetch(url);
      if (!res.ok) continue;
      const data: unknown = await res.json();
      const list = normalizeLocations(extractArray(data), "ward");
      if (list.length > 0) return list;
    } catch {
      // Try next endpoint
    }
  }
  return [];
}

export function useVietnamAddress(provinceCode: string | null) {
  const [provinces, setProvinces] = useState<VnLocation[]>([]);
  const [wards, setWards] = useState<VnLocation[]>([]);

  const [loadingProvinces, setLoadingProvinces] = useState(false);
  const [loadingWards, setLoadingWards] = useState(false);
  const [apiError, setApiError] = useState(false);

  // 1. Load 34 Provinces / Cities
  useEffect(() => {
    let active = true;
    const cacheKey = "cd_vn34_provinces_v2";
    const cached = readCache(cacheKey);
    if (cached) {
      setProvinces(cached);
      return;
    }

    setLoadingProvinces(true);
    setApiError(false);

    fetch(`${API_BASE}/provinces`)
      .then((res) => {
        if (!res.ok) throw new Error("Failed to fetch provinces");
        return res.json();
      })
      .then((data: unknown) => {
        if (!active) return;
        const list = normalizeLocations(extractArray(data), "province");
        if (list.length === 0) throw new Error("Empty provinces list");
        setProvinces(list);
        writeCache(cacheKey, list);
      })
      .catch(() => {
        if (active) setApiError(true);
      })
      .finally(() => {
        if (active) setLoadingProvinces(false);
      });

    return () => {
      active = false;
    };
  }, []);

  // 2. Load Wards / Communes directly from selected provinceCode
  useEffect(() => {
    if (!provinceCode) {
      setWards([]);
      return;
    }

    let active = true;
    const cacheKey = `cd_vn34_wards_v2_${provinceCode}`;
    const cached = readCache(cacheKey);
    if (cached) {
      setWards(cached);
      return;
    }

    setLoadingWards(true);
    fetchWardsWithFallback(provinceCode)
      .then((list) => {
        if (!active) return;
        if (list.length === 0) {
          setApiError(true);
          return;
        }
        setWards(list);
        writeCache(cacheKey, list);
      })
      .finally(() => {
        if (active) setLoadingWards(false);
      });

    return () => {
      active = false;
    };
  }, [provinceCode]);

  return {
    provinces,
    wards,
    loadingProvinces,
    loadingWards,
    apiError,
  };
}