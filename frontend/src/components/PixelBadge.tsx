import type { PixelArt } from '../badgeArt'

interface Props {
  art: PixelArt
  label: string
}

export function PixelBadge({ art, label }: Props) {
  return (
    <svg
      className="pixel-badge"
      viewBox={`0 0 ${art.rows[0].length} ${art.rows.length}`}
      shapeRendering="crispEdges"
      role="img"
      aria-label={label}
    >
      {art.rows.flatMap((row, y) =>
        [...row].map((cell, x) =>
          cell === '.' ? null : <rect key={`${x},${y}`} x={x} y={y} width={1} height={1} fill={art.palette[cell]} />,
        ),
      )}
    </svg>
  )
}
