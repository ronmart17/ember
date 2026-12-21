import { Clock, Star } from 'lucide-react'

const ROLES: Record<string, string> = { top: 'Top', jungle: 'Jungle', mid: 'Mid', bot: 'Bot', support: 'Support' }
export const RoleName = ({ role }: { role: string }) => ROLES[role] ?? 'Role unknown'

export const SignatureMark = () => (
  <Star
    className="size-3.5 shrink-0 fill-highlighter stroke-graphite"
    strokeWidth={1.5}
    role="img"
    aria-label="Signature pick"
  />
)

export const LastSeriesMark = () => (
  <Clock className="size-3.5 shrink-0 text-soft" strokeWidth={1.75} role="img" aria-label="Played last series" />
)
