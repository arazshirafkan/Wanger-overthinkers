import type { Role, Style, Technique } from './api.ts'
import { useMessages } from './i18n.ts'
import { Check } from './ui.tsx'

/** Role and techniques, for one conversation or as the default. */
export function StyleFields(props: { style: Style; onChange: (style: Style) => void }) {
  const messages = useMessages()
  const { style, onChange } = props
  return (
    <>
      <label className="inline">
        {messages.chat.role}
        <select
          value={style.role}
          onChange={(event) => onChange({ ...style, role: event.target.value as Role })}
        >
          {Object.entries(messages.roles).map(([role, name]) => (
            <option key={role} value={role}>
              {name}
            </option>
          ))}
        </select>
      </label>
      <fieldset>
        <legend>{messages.chat.techniques}</legend>
        {(Object.keys(messages.techniqueNames) as Technique[]).map((technique) => (
          <Check
            key={technique}
            label={messages.techniqueNames[technique]}
            checked={style.techniques.includes(technique)}
            onChange={(isOn) =>
              onChange({
                ...style,
                techniques: isOn
                  ? [...style.techniques, technique]
                  : style.techniques.filter((t) => t !== technique),
              })
            }
          />
        ))}
      </fieldset>
    </>
  )
}
