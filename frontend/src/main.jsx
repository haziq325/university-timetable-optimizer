import { StrictMode, useEffect, useState } from 'react'
import { createRoot } from 'react-dom/client'
import './styles.css'

const DAYS = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']
const FILTERS = [
  ['cohort', 'Cohort', 'cohort_id'],
  ['instructor', 'Instructor', 'instructor_id'],
  ['room', 'Room', 'room_id'],
]
const STATUS_MESSAGES = {
  INCOMPLETE: 'The greedy scheduler could not place every meeting. Try CP-SAT for a complete search.',
  INFEASIBLE: 'The current room, slot, and availability constraints rule out a complete timetable.',
  UNKNOWN: 'The solver did not return a schedule within its search budget. Try a longer time limit.',
  INVALID: 'The independent check found issues with the proposed timetable.',
  MODEL_INVALID: 'The optimizer could not solve the model.',
}

async function request(path, options) {
  const response = await fetch(`/api${path}`, options)
  const body = await response.json()
  if (!response.ok) {
    const message = Array.isArray(body.detail)
      ? body.detail.map((issue) => issue.msg).join(' ')
      : body.detail
    throw new Error(message || 'The server could not complete the request.')
  }
  return body
}

function post(path, body) {
  return request(path, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
}

async function readFiles(files) {
  const entries = await Promise.all(files.map(async (file) => [
    file.name,
    new TextDecoder('utf-8', { fatal: true }).decode(await file.arrayBuffer()),
  ]))
  return Object.fromEntries(entries)
}

function Timetable({ meetings }) {
  const [filters, setFilters] = useState({})
  const times = [...new Set(meetings.map((meeting) => meeting.start_time))].sort()
  const visible = meetings.filter((meeting) => (
    Object.entries(filters).every(([key, value]) => !value || meeting[key] === value)
  ))
  const cells = new Map()
  for (const meeting of visible) {
    const key = `${meeting.weekday}-${meeting.start_time}`
    const entries = cells.get(key) || []
    entries.push(meeting)
    cells.set(key, entries)
  }

  return (
    <>
      <div className="filters">
        {FILTERS.map(([field, label, id]) => (
          <label key={field}>
            {label}
            <select value={filters[id] || ''} onChange={(event) => setFilters({
              ...filters, [id]: event.target.value,
            })}>
              <option value="">All {label.toLowerCase()}s</option>
              {[...new Map(meetings.map((meeting) => [meeting[id], meeting[field]]))]
                .sort((left, right) => left[1].localeCompare(right[1]))
                .map(([value, name]) => <option key={value} value={value}>{name}</option>)}
            </select>
          </label>
        ))}
      </div>
      {visible.length === 0 && <p className="notice" role="status">No meetings match these filters.</p>}
      <div className="table-wrap" tabIndex={0} aria-label="Scrollable timetable">
        <table aria-label="Weekly timetable">
          <thead>
            <tr>
              <th scope="col">Time</th>
              {DAYS.map((day) => <th scope="col" key={day}>{day}</th>)}
            </tr>
          </thead>
          <tbody>
            {times.map((time) => (
              <tr key={time}>
                <th scope="row">{time}</th>
                {DAYS.map((day) => (
                  <td key={day}>
                    {(cells.get(`${day}-${time}`) || []).map((meeting) => (
                      <article className="meeting" key={`${meeting.section_id}-${meeting.session_number}`}>
                        <span className="course-id">{meeting.course_id}</span>
                        <strong>{meeting.course}</strong>
                        <span>{meeting.room}</span>
                        <span>{meeting.instructor} · {meeting.cohort}</span>
                      </article>
                    ))}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  )
}

function ScheduleResult({ schedule, csvUrl = `/api/schedules/${schedule.id}/csv`, download }) {
  const { metrics, status, valid } = schedule
  return (
    <section className="schedule" aria-labelledby="schedule-title">
      <div className="schedule-heading">
        <h2 id="schedule-title">Weekly timetable</h2>
        {valid && <a className="secondary" href={csvUrl} download={download}>Export CSV</a>}
      </div>
      <dl className="metrics" aria-label="Schedule results">
        <div><dt>Solver status</dt><dd className={valid ? 'success' : 'failure'}>{status}</dd></div>
        <div><dt>Meetings placed</dt><dd>{metrics.assigned} / {metrics.required}</dd></div>
        <div><dt>Runtime</dt><dd>{metrics.runtime_ms.toFixed(2)} ms</dd></div>
        <div><dt>Hard conflicts</dt><dd>{metrics.assigned || valid ? metrics.hard_conflicts : '—'}</dd></div>
        <div><dt>Early starts</dt><dd>{metrics.early_penalty ?? '—'}</dd></div>
      </dl>
      {valid ? <Timetable meetings={schedule.assignments} /> : (
        <div className="notice failure" role="status">
          <p>{schedule.detail || STATUS_MESSAGES[status]}</p>
          {schedule.issues.length > 0 && (
            <ul>{schedule.issues.map((issue, index) => (
              <li key={`${issue.code}-${index}`}>{issue.message}</li>
            ))}</ul>
          )}
        </div>
      )}
    </section>
  )
}

function App() {
  const [files, setFiles] = useState([])
  const [datasetId, setDatasetId] = useState('')
  const [algorithm, setAlgorithm] = useState('cp-sat')
  const [timeLimit, setTimeLimit] = useState('5')
  const [schedule, setSchedule] = useState(null)
  const [loading, setLoading] = useState('')
  const [error, setError] = useState('')

  useEffect(() => {
    const scheduleId = new URLSearchParams(window.location.search).get('schedule')
    if (!scheduleId) return
    const controller = new AbortController()
    setLoading('Loading saved timetable…')
    request(`/schedules/${encodeURIComponent(scheduleId)}`, { signal: controller.signal })
      .then((saved) => {
        setSchedule(saved)
        setDatasetId(saved.dataset_id)
        setAlgorithm(saved.algorithm)
      })
      .catch((failure) => {
        if (!controller.signal.aborted) setError(failure.message)
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading('')
      })
    return () => controller.abort()
  }, [])

  async function generate(event) {
    event.preventDefault()
    setError('')
    try {
      let id = datasetId
      if (!id) {
        setLoading('Importing CSV files…')
        const dataset = await post('/datasets', { files: await readFiles(files) })
        id = dataset.id
        setDatasetId(id)
      }
      setLoading('Generating timetable…')
      const result = await post('/schedules', {
        dataset_id: id, algorithm,
        ...(algorithm === 'cp-sat' ? { time_limit: Number(timeLimit) } : {}),
      })
      setSchedule(result)
      const url = new URL(window.location.href)
      url.searchParams.set('schedule', result.id)
      window.history.replaceState(null, '', url)
    } catch (failure) {
      setError(failure.message)
    } finally {
      setLoading('')
    }
  }

  return (
    <main className="page">
      <header className="page-header">
        <h1>University Timetable Optimizer</h1>
      </header>
      <form onSubmit={generate} className="setup" aria-label="Generate a timetable">
        <div className="file-field">
          <label htmlFor="csv-files">Dataset CSV files</label>
          <input id="csv-files" type="file" accept=".csv,text/csv" multiple disabled={Boolean(loading)}
            aria-describedby="file-help" onChange={(event) => {
              setFiles(Array.from(event.target.files))
              setDatasetId('')
              setError('')
            }} />
          <small id="file-help">{datasetId ? 'Dataset imported. Choose files to replace it.' : 'Select all seven CSV files from the same dataset.'}</small>
        </div>
        <label>
          Algorithm
          <select value={algorithm} disabled={Boolean(loading)} onChange={(event) => setAlgorithm(event.target.value)}>
            <option value="cp-sat">CP-SAT optimizer</option>
            <option value="greedy">Greedy baseline</option>
          </select>
        </label>
        {algorithm === 'cp-sat' && (
          <label>
            Time limit (seconds)
            <input type="number" min="0.001" max="60" step="0.001" required
              value={timeLimit} disabled={Boolean(loading)} onChange={(event) => setTimeLimit(event.target.value)} />
          </label>
        )}
        <button disabled={Boolean(loading) || (!datasetId && !files.length)}>Generate timetable</button>
      </form>
      {loading && <p className="notice" role="status">{loading}</p>}
      {error && <p className="notice failure" role="alert">{error}</p>}
      {schedule && <ScheduleResult key={schedule.id} schedule={schedule} />}
    </main>
  )
}

const root = createRoot(document.getElementById('root'))
if (import.meta.env.MODE === 'space') {
  Promise.all([import('./space-sample.json'), import('./space-sample.csv?url&no-inline')])
    .then(([schedule, csv]) => root.render(
      <main className="page">
        <header className="page-header">
          <h1>University Timetable Optimizer</h1>
        </header>
        <p>Explore the sample timetable generated with CP-SAT. Run the local app to schedule a new dataset.</p>
        <ScheduleResult schedule={schedule.default} csvUrl={csv.default} download="sample-timetable.csv" />
      </main>,
    ))
} else {
  root.render(<StrictMode><App /></StrictMode>)
}
