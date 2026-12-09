const QTYPE_NAMES: Record<number, string> = {
  1: "A",
  2: "NS",
  5: "CNAME",
  6: "SOA",
  12: "PTR",
  15: "MX",
  16: "TXT",
  28: "AAAA",
  41: "OPT",
  65: "HTTPS",
  255: "ANY",
};

export function formatNumber(n: number): string {
  return new Intl.NumberFormat().format(n);
}

export function formatMs(ms: number): string {
  return `${ms.toFixed(ms < 10 ? 2 : 1)} ms`;
}

export function formatTime(unixSeconds: number): string {
  return new Date(unixSeconds * 1000).toLocaleTimeString([], {
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
  });
}

export function formatDateTime(unixSeconds?: number | null): string {
  if (!unixSeconds) return "Never";
  return new Date(unixSeconds * 1000).toLocaleString();
}

export function formatQType(qtype: number): string {
  return QTYPE_NAMES[qtype] ?? `TYPE${qtype}`;
}
