import Link from "next/link";
import type { ReactNode } from "react";

export const PersonLink = ({ id, children }: { id: string; children: ReactNode }) => <Link className="link" href={`/politician/?id=${encodeURIComponent(id)}`}>{children}</Link>;
export const TickerLink = ({ t, children }: { t: string; children?: ReactNode }) => <Link className="link font-medium" href={`/company/?t=${encodeURIComponent(t)}`}>{children ?? t}</Link>;
export const FilingLink = ({ doc, children }: { doc: string; children: ReactNode }) => <Link className="link" href={`/filing/?doc=${encodeURIComponent(doc)}`}>{children}</Link>;
