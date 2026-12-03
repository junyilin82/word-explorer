import { useCallback, useEffect, useState } from 'react'
import {
  fetchLesson,
  fetchProgress,
  fetchToday,
  fetchWeek,
  startWeeklyTest,
  type Progress,
  type Question,
  type Lesson,
  type Week,
  type WeeklyTest,
} from './api'
import { Blitz } from './components/Blitz'
import { CatchUp } from './components/CatchUp'
import { Collection } from './components/Collection'
import { Debate } from './components/Debate'
import { Done } from './components/Done'
import { LearnCards } from './components/LearnCards'
import { Parent } from './components/Parent'
import { Practice } from './components/Practice'
import { StatsBar } from './components/StatsBar'
import { TestDone } from './components/TestDone'
import { WeekendHome } from './components/WeekendHome'
import { resumeScreen, withAnswer, type Screen } from './lesson'
import './App.css'

export default function App() {
  const [week, setWeek] = useState<Week | null>(null)
  const [today, setToday] = useState<Lesson | null>(null)
  // The lesson being worked on: today's, or a missed day being caught up.
  const [lesson, setLesson] = useState<Lesson | null>(null)
  const [test, setTest] = useState<WeeklyTest | null>(null)
  const [progress, setProgress] = useState<Progress | null>(null)
  const [screen, setScreen] = useState<Screen>('home')
  const [error, setError] = useState<string | null>(null)

  const fail = (e: Error) => setError(e.message)

  const refreshProgress = useCallback(() => {
    fetchProgress().then(setProgress, fail)
  }, [])

  const refreshWeek = useCallback(() => {
    fetchWeek().then((w) => {
      setWeek(w)
      // Weekends are for the challenge, so don't hand out new words.
      if (!w.weekend_challenge) fetchToday().then(setToday, fail)
    }, fail)
  }, [])

  useEffect(() => {
    refreshWeek()
    refreshProgress()
  }, [refreshWeek, refreshProgress])

  const goHome = () => {
    setScreen('home')
    refreshWeek()
    refreshProgress()
  }

  const openLesson = (opened: Lesson) => {
    setLesson(opened)
    setScreen(resumeScreen(opened))
  }

  const catchUp = (day: string) => {
    fetchLesson(day).then(openLesson, fail)
  }

  const openTest = () => {
    startWeeklyTest().then((t) => {
      setTest(t)
      setScreen(t.completed ? 'test-done' : 'test')
    }, fail)
  }

  const finishTest = () => {
    // The server scores the test and may change the level once it's complete.
    startWeeklyTest().then((t) => {
      setTest(t)
      setScreen('test-done')
      refreshProgress()
    }, fail)
  }

  const handleAnswered = (answered: Question) => {
    setLesson((current) => current && withAnswer(current, answered))
    refreshProgress()
  }

  const handleTestAnswered = (answered: Question) => {
    setTest((current) => current && withAnswer(current, answered))
    refreshProgress()
  }

  if (error) return <main className="app"><p className="error">Can't reach the app server. ({error})</p></main>
  if (!week || !progress || (!week.weekend_challenge && !today)) return <main className="app"><p>Loading…</p></main>

  return (
    <main className="app">
      <header className="top">
        <button className="brand" onClick={goHome}>📚 Word Explorer</button>
        <nav className="nav">
          <button className="nav-link" onClick={() => setScreen('collection')}>🏅 My Words</button>
          <button className="nav-link" onClick={() => setScreen('parent')} aria-label="Parent view">👪</button>
        </nav>
      </header>
      {screen === 'home' && week.weekend_challenge && (
        <WeekendHome
          week={week}
          progress={progress}
          onBlitz={() => setScreen('blitz')}
          onTest={openTest}
          onCatchUp={catchUp}
        />
      )}
      {screen === 'home' && today && (
        <section className="panel center">
          <h1>Hi, explorer! 👋</h1>
          <StatsBar progress={progress} />
          {today.words.length === 0 ? (
            <p>You've learned every word we have. Amazing! 🎓</p>
          ) : (
            <button className="primary big" onClick={() => openLesson(today)}>
              {today.completed ? "See today's results" : `Start today's ${today.words.length} words 🚀`}
            </button>
          )}
          <button className="secondary big" onClick={() => setScreen('debate')}>
            🎤 Today's debate
          </button>
          <CatchUp days={week.catch_up_days} onCatchUp={catchUp} />
        </section>
      )}
      {screen === 'learn' && lesson && <LearnCards words={lesson.words} onDone={() => setScreen('practice')} />}
      {screen === 'practice' && lesson && (
        <Practice
          key={lesson.day}
          questions={lesson.questions}
          onAnswered={handleAnswered}
          onDone={() => setScreen('done')}
        />
      )}
      {screen === 'done' && lesson && <Done lesson={lesson} progress={progress} onHome={goHome} />}
      {screen === 'blitz' && <Blitz previousBest={week.blitz_best} onExit={goHome} />}
      {screen === 'test' && test && (
        <Practice questions={test.questions} onAnswered={handleTestAnswered} onDone={finishTest} />
      )}
      {screen === 'test-done' && test && <TestDone test={test} onHome={goHome} />}
      {screen === 'debate' && <Debate onProgress={refreshProgress} onHome={goHome} />}
      {screen === 'collection' && <Collection />}
      {screen === 'parent' && <Parent />}
    </main>
  )
}
