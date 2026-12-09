import type { ParsedHeaderInfo } from "@/api/schema";

interface HeaderInspectorProps {
  header: ParsedHeaderInfo;
}

export function HeaderInspector({ header }: HeaderInspectorProps) {
  const bytes = header.raw_hex.match(/.{1,2}/g) ?? [];

  return (
    <div className="space-y-4 font-mono">
      {/* 12-Octet Wire Strip */}
      <div>
        <div className="mb-1.5 text-[10px] uppercase tracking-widest text-[var(--fg-muted)]">
          12-Octet Big-Endian Wire Header (!6H)
        </div>
        <div className="grid grid-cols-6 gap-1.5 sm:grid-cols-12">
          {bytes.map((b, i) => (
            <div
              key={i}
              className="flex flex-col items-center rounded border bg-[var(--surface-elevated)] py-1.5"
            >
              <span className="text-[9px] text-[var(--fg-muted)]">B{i}</span>
              <span className="text-xs font-black uppercase text-cyan-600 dark:text-cyan-300">
                {b}
              </span>
            </div>
          ))}
        </div>
      </div>

      {/* RFC 1035 §4.1.1 16-Bit Register Layout */}
      <div>
        <div className="mb-1.5 flex justify-between text-[10px] uppercase tracking-widest text-[var(--fg-muted)]">
          <span>RFC 1035 §4.1.1 Bit-Field Register Map</span>
          <span>16-Bit Words</span>
        </div>
        <div className="overflow-hidden rounded-md border bg-[var(--surface-elevated)] text-xs">
          {/* Word 0: ID */}
          <div className="flex items-center justify-between border-b px-3 py-2">
            <span className="text-[10px] text-[var(--fg-muted)]">WORD 0 [0..15] :: ID</span>
            <span className="font-bold text-cyan-600 dark:text-cyan-300">
              0x{header.id.toString(16).padStart(4, "0").toUpperCase()} ({header.id})
            </span>
          </div>

          {/* Word 1: Flags */}
          <div className="grid grid-cols-5 divide-x border-b text-center sm:grid-cols-10">
            {[
              { k: "QR", v: header.qr },
              { k: "OP", v: header.opcode },
              { k: "AA", v: header.aa },
              { k: "TC", v: header.tc },
              { k: "RD", v: header.rd },
              { k: "RA", v: header.ra },
              { k: "Z", v: header.z },
              { k: "AD", v: header.ad },
              { k: "CD", v: header.cd },
              { k: "RCODE", v: header.rcode },
            ].map((bit) => (
              <div key={bit.k} className="p-2">
                <div className="text-[9px] text-[var(--fg-muted)]">{bit.k}</div>
                <div className="mt-0.5 font-black">{bit.v}</div>
              </div>
            ))}
          </div>

          {/* Words 2..5: Section Counts */}
          <div className="grid grid-cols-2 divide-x sm:grid-cols-4">
            {[
              { k: "QDCOUNT", v: header.qdcount },
              { k: "ANCOUNT", v: header.ancount },
              { k: "NSCOUNT", v: header.nscount },
              { k: "ARCOUNT", v: header.arcount },
            ].map((cnt) => (
              <div key={cnt.k} className="flex items-center justify-between px-3 py-2">
                <span className="text-[10px] text-[var(--fg-muted)]">{cnt.k}</span>
                <span className="font-black tabular-nums">{cnt.v}</span>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
