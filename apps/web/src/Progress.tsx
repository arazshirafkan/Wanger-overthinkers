import { useCallback, useEffect, useState } from 'react'
import {
  api,
  type Exercise,
  type ExerciseKind,
  type Goal,
  type Report,
  type Resource,
} from './api.ts'
import { onSubmit, useAction } from './helpers.ts'
import { useMessages } from './i18n.ts'
import { Check, ErrorNote, Field, HelpNote } from './ui.tsx'

type Saved = { resources: Resource[] }

export function Progress() {
  const messages = useMessages()
  const text = messages.progress
  const [goals, setGoals] = useState<Goal[]>([])
  const [exercises, setExercises] = useState<Exercise[]>([])
  const [report, setReport] = useState<Report>()
  const [resources, setResources] = useState<Resource[]>([])
  const { error, run } = useAction()

  const load = useCallback(async () => {
    const [nextGoals, nextExercises, nextReport] = await Promise.all([
      api<Goal[]>('GET', '/goals'),
      api<Exercise[]>('GET', '/exercises'),
      api<Report>('GET', '/report'),
    ])
    setGoals(nextGoals)
    setExercises(nextExercises)
    setReport(nextReport)
  }, [])
  // Load once; `run` is recreated on every render and is not a dependency.
  // oxlint-disable-next-line react/exhaustive-deps
  useEffect(() => void run(load), [load])

  const change = (action: () => Promise<void>) =>
    void run(async () => {
      await action()
      await load()
    })
  const saved = (result: Saved) => {
    setResources(result.resources)
    void run(load)
  }

  return (
    <main className="narrow">
      <h1>{text.title}</h1>
      {error && <ErrorNote>{error}</ErrorNote>}
      {resources.length > 0 && <HelpNote resources={resources} />}

      <h2>{text.goals}</h2>
      <p>{text.goalsText}</p>
      <GoalForm onSaved={saved} />
      <ul className="plain">
        {goals.map((goal) => (
          <li key={goal.id} className="card">
            <p dir="auto">
              <strong>{goal.title}</strong>
              {goal.next_step && ` — ${goal.next_step}`}
            </p>
            <p className="muted">
              {text.status[goal.status]}
              {goal.share_with_assistant && ` · ${text.shared}`}
            </p>
            <div className="row">
              {(['open', 'done', 'dropped'] as const)
                .filter((status) => status !== goal.status)
                .map((status) => (
                  <button
                    key={status}
                    type="button"
                    onClick={() =>
                      change(() => api('PUT', `/goals/${goal.id}`, { ...goal, status }))
                    }
                  >
                    {text.setStatus[status]}
                  </button>
                ))}
              <button
                type="button"
                className="danger"
                aria-label={`${messages.remove}: ${goal.title}`}
                onClick={() => change(() => api('DELETE', `/goals/${goal.id}`))}
              >
                {messages.remove}
              </button>
            </div>
          </li>
        ))}
      </ul>

      <h2>{text.exercises}</h2>
      <p>{text.exercisesText}</p>
      <ExerciseForm onSaved={saved} />
      <ul className="plain">
        {exercises.map((exercise) => (
          <li key={exercise.id} className="card">
            <details>
              <summary>
                {text.kinds[exercise.kind].name} ·{' '}
                {new Date(exercise.created_at).toLocaleDateString(document.documentElement.lang)}
              </summary>
              <dl>
                {Object.entries(exercise.answers)
                  .filter(([, answer]) => answer)
                  .map(([question, answer]) => (
                    <div key={question}>
                      <dt>{questionsOf(text.kinds, exercise.kind)[question]}</dt>
                      <dd dir="auto">{answer}</dd>
                    </div>
                  ))}
              </dl>
              <button
                type="button"
                className="danger"
                onClick={() => change(() => api('DELETE', `/exercises/${exercise.id}`))}
              >
                {messages.remove}
              </button>
            </details>
          </li>
        ))}
      </ul>

      {report && (
        <>
          <h2>{text.report}</h2>
          <p>{text.reportText}</p>
          <dl className="numbers">
            {(['messages', 'exercises', 'goals_done', 'goals_open'] as const).map((name) => (
              <div key={name}>
                <dt>{text.numbers[name]}</dt>
                <dd>{report[name]}</dd>
              </div>
            ))}
            {report.tension && (
              <div>
                <dt>{text.numbers.tension}</dt>
                <dd>
                  <bdi>
                    {report.tension.average_before} → {report.tension.average_after}
                  </bdi>
                </dd>
              </div>
            )}
          </dl>
        </>
      )}
    </main>
  )
}

function questionsOf(
  kinds: Record<ExerciseKind, { questions: Record<string, string> }>,
  kind: ExerciseKind,
): Record<string, string> {
  return kinds[kind].questions
}

function GoalForm({ onSaved }: { onSaved: (result: Saved) => void }) {
  const text = useMessages().progress
  const [title, setTitle] = useState('')
  const [step, setStep] = useState('')
  const [isShared, setIsShared] = useState(false)
  const { busy, error, run } = useAction()

  function save() {
    void run(async () => {
      const goal = { title, next_step: step, share_with_assistant: isShared }
      onSaved(await api<Saved>('POST', '/goals', goal))
      setTitle('')
      setStep('')
      setIsShared(false)
    })
  }
  return (
    <form onSubmit={onSubmit(save)}>
      <Field label={text.goal} value={title} onChange={setTitle} maxLength={200} />
      <Field
        label={text.nextStep}
        value={step}
        onChange={setStep}
        required={false}
        maxLength={200}
      />
      <Check label={text.share} checked={isShared} onChange={setIsShared} />
      {error && <ErrorNote>{error}</ErrorNote>}
      <button type="submit" disabled={busy}>
        {text.addGoal}
      </button>
    </form>
  )
}

function ExerciseForm({ onSaved }: { onSaved: (result: Saved) => void }) {
  const messages = useMessages()
  const text = messages.progress
  const [kind, setKind] = useState<ExerciseKind>()
  const [answers, setAnswers] = useState<Record<string, string>>({})
  const [before, setBefore] = useState('')
  const [after, setAfter] = useState('')
  const { busy, error, run } = useAction()

  function close() {
    setKind(undefined)
    setAnswers({})
    setBefore('')
    setAfter('')
  }
  function save() {
    void run(async () => {
      const result = await api<Saved>('POST', '/exercises', {
        kind,
        answers,
        tension_before: before === '' ? null : Number(before),
        tension_after: after === '' ? null : Number(after),
      })
      close()
      onSaved(result)
    })
  }

  if (!kind) {
    return (
      <div className="row">
        {(Object.keys(text.kinds) as ExerciseKind[]).map((name) => (
          <button key={name} type="button" onClick={() => setKind(name)}>
            {text.kinds[name].name}
          </button>
        ))}
      </div>
    )
  }
  const tension = (label: string, value: string, onChange: (value: string) => void) => (
    <Field
      label={label}
      type="number"
      min={0}
      max={10}
      required={false}
      value={value}
      onChange={onChange}
    />
  )
  return (
    <form className="card" onSubmit={onSubmit(save)}>
      <h3>{text.kinds[kind].name}</h3>
      {tension(text.before, before, setBefore)}
      {Object.entries(questionsOf(text.kinds, kind)).map(([question, label]) => (
        <label key={question} className="field">
          {label}
          <textarea
            rows={2}
            dir="auto"
            maxLength={2000}
            value={answers[question] ?? ''}
            onChange={(event) => setAnswers({ ...answers, [question]: event.target.value })}
          />
        </label>
      ))}
      {tension(text.after, after, setAfter)}
      {error && <ErrorNote>{error}</ErrorNote>}
      <div className="row">
        <button
          type="submit"
          className="primary"
          disabled={busy || !Object.values(answers).some((answer) => answer.trim())}
        >
          {messages.save}
        </button>
        <button type="button" onClick={close}>
          {messages.cancel}
        </button>
      </div>
    </form>
  )
}
