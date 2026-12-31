import { Text, Input, Spacer, Button, Card, Modal, Radio } from "@nextui-org/react"
import { useState, useEffect, useRef, useMemo, useCallback, memo } from "react"
import { Voice, Search } from 'react-iconly'
import './animation.css'
import axios from "axios"

const API_BASE = "http://127.0.0.1:8000"

const INITIAL_VISIBLE = 40
const LOAD_MORE_STEP = 40

function escapeRegExp(s) {
  return s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")
}

/** 纯文本 + 命中词列表 → React 节点（<mark>）；正则分段，避免逐字符海量节点 */
function highlightParts(text, hlTerms) {
  if (!text) return null
  const raw = hlTerms
    .map((t) => String(t).trim())
    .filter((t) => t.length >= 2)
  const terms = [...new Set(raw)].sort((a, b) => b.length - a.length)
  if (terms.length === 0) return text
  const pattern = terms.map(escapeRegExp).join("|")
  const re = new RegExp(`(${pattern})`, "gi")
  const nodes = []
  let last = 0
  let k = 0
  let m
  while ((m = re.exec(text)) !== null) {
    if (m.index > last) {
      nodes.push(text.slice(last, m.index))
    }
    nodes.push(
      <mark key={`h-${k++}`} className="hit-mark">
        {m[0]}
      </mark>
    )
    last = m.index + m[0].length
  }
  if (last < text.length) {
    nodes.push(text.slice(last))
  }
  return nodes.length ? <>{nodes}</> : text
}

const useSpeechRecognition = () => {
  const [transcript, setTranscript] = useState('')
  const [isListening, setIsListening] = useState(false)
  const [isFinal, setIsFinal] = useState(false)
  const recognitionRef = useRef(null)
  const SpeechRecognition = typeof window !== 'undefined' && (window.SpeechRecognition || window.webkitSpeechRecognition)
  const supported = !!SpeechRecognition

  useEffect(() => {
    if (!supported) return
    const recognition = new SpeechRecognition()
    recognition.continuous = true
    recognition.interimResults = true
    recognition.lang = 'en-US'

    recognition.onresult = (event) => {
      let interim = ''
      let final = ''
      for (let i = event.resultIndex; i < event.results.length; i++) {
        const result = event.results[i]
        if (result.isFinal) {
          final += result[0].transcript
          setIsFinal(true)
        } else {
          interim += result[0].transcript
        }
      }
      setTranscript(final || interim)
    }

    recognition.onend = () => setIsListening(false)
    recognitionRef.current = recognition
    return () => recognition.abort()
  }, [supported, SpeechRecognition])

  const start = () => {
    if (recognitionRef.current && !isListening) {
      setTranscript('')
      setIsFinal(false)
      recognitionRef.current.start()
      setIsListening(true)
    }
  }

  const stop = () => {
    if (recognitionRef.current && isListening) {
      recognitionRef.current.stop()
      setIsListening(false)
    }
  }

  return { transcript, isListening, isFinal, start, stop, supported }
}

const ResultCard = memo(function ResultCard({
  e,
  queryHighlightTerms,
  isExpanded,
  relevance,
  onToggleAbstract,
  onRelevance,
}) {
  const fullAbstract = (e.abstract || "").trim()
  const titleOnly = (e.title || "").trim()
  const snippetText = (e.snippet || "").trim()
  const fullExpandedBody = fullAbstract || titleOnly
  const highlightTerms = useMemo(
    () => [
      ...String(e.match || "").split(/\s+/).filter(Boolean),
      ...queryHighlightTerms,
    ],
    [e.match, queryHighlightTerms]
  )
  const collapsedBody = snippetText || fullAbstract || titleOnly
  const showBody = isExpanded ? fullExpandedBody : collapsedBody
  const canExpand =
    fullExpandedBody.length > 0 &&
    (isExpanded ||
      (snippetText
        ? fullExpandedBody.length > snippetText.length
        : fullExpandedBody.length > 180))

  return (
    <div className="result-card">
      <Card className="result-card-inner">
        <Card.Header className="result-card-header">
          <Text b className="result-title">
            {e.title || "(No title)"}
          </Text>
        </Card.Header>
        <Card.Divider />
        <Card.Body className="result-card-body">
          {e.match && (
            <Text size="sm" className="matched-keywords">
              Matched: {e.match.trim()}
            </Text>
          )}
          {e.author && (
            <Text size="sm" className="result-authors">
              {e.author.trim()}
            </Text>
          )}
          {e.date && (
            <Text size="xs" className="result-date">
              {e.date.trim()}
            </Text>
          )}
          {collapsedBody && (
            <div
              className={`result-abstract ${isExpanded ? "" : "abstract-text"}`}
            >
              {highlightParts(showBody, highlightTerms)}
            </div>
          )}
          {canExpand && (
            <Button
              size="xs"
              light
              onPress={() => onToggleAbstract(e.key)}
              className="show-more-btn"
            >
              {isExpanded ? "Show less" : "Show more"}
            </Button>
          )}
        </Card.Body>
        <Card.Divider />
        <Card.Footer className="result-card-footer">
          <div className="result-footer-inner">
            <div className="result-footer-left">
              <span className="score-badge">Score: {e.md}</span>
              <Button
                size="xs"
                color={relevance === true ? "success" : "default"}
                flat={relevance !== true}
                onPress={() => onRelevance(e.key, true)}
              >
                Relevant
              </Button>
              <Button
                size="xs"
                color={relevance === false ? "error" : "default"}
                flat={relevance !== false}
                onPress={() => onRelevance(e.key, false)}
              >
                Irrelevant
              </Button>
            </div>
            {e.url && (
              <a
                href={e.url.trim()}
                target="_blank"
                rel="noopener noreferrer"
                className="view-paper-link"
              >
                <Button size="sm" color="primary" auto>
                  View Paper
                </Button>
              </a>
            )}
          </div>
        </Card.Footer>
      </Card>
    </div>
  )
})

function App() {
  const { transcript, isListening, isFinal, start, stop, supported } = useSpeechRecognition()
  const [inputValue, setInputValue] = useState('')
  const [results, setResults] = useState([])
  const [rateOpen, setRateOpen] = useState(false)
  const [rateBut, setRateBut] = useState(true)
  const [rateScore, setRateScore] = useState('-1')
  const [isSearched, setIsSearched] = useState(false)
  const [isLoading, setIsLoading] = useState(false)
  const [error, setError] = useState(null)
  const [relevanceMap, setRelevanceMap] = useState({})
  const [evalMetrics, setEvalMetrics] = useState(null)
  const [expandedAbstracts, setExpandedAbstracts] = useState({})
  const [visibleCount, setVisibleCount] = useState(INITIAL_VISIBLE)
  const inputRef = useRef('')

  const queryHighlightTerms = useMemo(
    () => String(inputValue || "").split(/\s+/).filter(Boolean),
    [inputValue]
  )

  const visibleResults = useMemo(
    () => results.slice(0, visibleCount),
    [results, visibleCount]
  )

  useEffect(() => {
    setVisibleCount(INITIAL_VISIBLE)
  }, [results])

  useEffect(() => {
    if (transcript) {
      setInputValue(transcript)
      inputRef.current = transcript
      if (isFinal) {
        stop()
        handleSearch(transcript)
      }
    }
  }, [transcript, isFinal])

  const handleSearch = (searchText) => {
    const raw = typeof searchText === 'string' ? searchText : (inputRef.current ?? inputValue ?? '')
    const text = String(raw).trim()
    if (text !== '') {
      setIsLoading(true)
      setError(null)
      axios.get(`${API_BASE}/21_taem`, { params: { message: text } })
        .then((res) => {
          const data = res.data
          setResults(Array.isArray(data) ? data : [])
          setRateBut(false)
          setIsSearched(true)
          setRelevanceMap({})
          setEvalMetrics(null)
          setExpandedAbstracts({})
          const wrapper = document.querySelector('.search-wrapper')
          if (wrapper) {
            wrapper.classList.add('animate')
            setTimeout(() => wrapper.classList.remove('animate'), 500)
          }
        })
        .catch((err) => {
          setError(err.response?.data?.detail ?? err.message ?? 'Search failed')
          setResults([])
        })
        .finally(() => setIsLoading(false))
    }
  }

  const handleRate = () => {
    const score = String(rateScore ?? '')
    if (score !== '' && score !== '-1') {
      axios.post(`${API_BASE}/rate`, {
        query: String(inputValue ?? ''),
        rate: score
      }).catch((err) => console.error('Rate failed:', err.response?.data ?? err.message))
    }
  }

  const handleRateClose = () => {
    setRateOpen(false)
    setRateBut(true)
    handleRate()
  }

  const handleKeyDown = (e) => {
    if (e.key === 'Enter') handleSearch()
  }

  const keyUp = (e) => {
    const v = (e?.target?.value ?? e ?? '')
    setInputValue(v)
    inputRef.current = v
  }

  const handleVoiceClick = () => {
    if (isListening) {
      stop()
      handleSearch(transcript)
    } else {
      start()
    }
  }

  const setRelevance = useCallback((docId, relevant) => {
    setRelevanceMap((prev) => ({ ...prev, [docId]: relevant }))
    setEvalMetrics(null)
  }, [])

  const toggleAbstract = useCallback((key) => {
    setExpandedAbstracts((prev) => ({ ...prev, [key]: !prev[key] }))
  }, [])

  const handleSubmitEval = () => {
    const items = results.map(r => ({
      doc_id: r.key,
      relevant: relevanceMap[r.key] === true
    }))
    if (items.length === 0) return
    axios.post(`${API_BASE}/evaluate`, { query: inputValue, items })
      .then((res) => setEvalMetrics(res.data))
      .catch((err) => console.error('Evaluate failed:', err.response?.data ?? err.message))
  }

  const searchVal = isListening ? transcript : inputValue

  return (
    <div
      className={`app-shell app-root${results.length > 0 ? " has-results" : ""}`}
    >
      <Modal open={rateOpen} onClose={handleRateClose}>
        <Modal.Header>
          <Text b>How do you think of the search results?</Text>
        </Modal.Header>
        <Modal.Body>
          <Radio.Group value={rateScore} onChange={(val) => setRateScore(val ?? '-1')}>
            <Radio value="1">Very bad</Radio>
            <Radio value="2">Bad</Radio>
            <Radio value="3">Just so so</Radio>
            <Radio value="4">Good</Radio>
            <Radio value="5">Excellent</Radio>
          </Radio.Group>
        </Modal.Body>
      </Modal>

      {/* 搜索区域 */}
      <header className="hero-header">
        <div className="search-wrapper">
          <h1 className="page-title">Paper Search</h1>
          <p className="page-subtitle">
            检索 ACM 论文摘要与标题 · TF-IDF 加权排序
          </p>
          <Spacer y={2} />
          <div className="search-row">
            <div className="search-bar">
            <Button
              onPress={handleVoiceClick}
              icon={
                isListening ? (
                  <Voice set="bold" primaryColor="#f43f5e" />
                ) : (
                  <Voice set="broken" primaryColor="#0d9488" />
                )
              }
              auto
              bordered
              color="primary"
              disabled={!supported}
              title={!supported ? "Browser does not support speech" : (isListening ? "Stop" : "Voice search")}
              aria-label="Voice search"
              className="search-voice-btn"
            />
            <Input
              aria-label="Search"
              clearable
              bordered
              color="primary"
              placeholder="Search papers by keyword..."
              value={searchVal}
              onKeyDown={handleKeyDown}
              onChange={keyUp}
              disabled={isLoading}
              status={error ? "error" : "default"}
              css={{ flex: 1, minWidth: 0 }}
            />
            <button
              type="button"
              className="search-btn"
              onClick={() => handleSearch(searchVal)}
              disabled={isLoading}
              aria-label="Search"
            >
              <Search set="light" primaryColor="#0f766e" />
            </button>
          </div>
          <div className="search-actions">
            <button
              type="button"
              className="action-btn"
              onClick={() => setRateOpen(true)}
              disabled={rateBut}
            >
              Rate
            </button>
            <button
              type="button"
              className="action-btn"
              onClick={handleSubmitEval}
              disabled={results.length === 0}
            >
              Submit Eval
            </button>
          </div>
        </div>
        {isLoading && (
          <p className="loading-text loading-dots">Searching...</p>
        )}
        {error && (
          <p className="error-text">{error}</p>
        )}
        </div>
      </header>

      {/* 结果区域 */}
      {results.length === 0 ? (
        <div className="empty-state">
          {isSearched && !isLoading && (
            <p className="empty-text">No results found. Try different keywords.</p>
          )}
        </div>
      ) : (
        <div className="results-container">
          {evalMetrics && (
            <div className="eval-metrics">
              <span><strong>P@5:</strong> {evalMetrics.p_at_5}</span>
              <span><strong>P@10:</strong> {evalMetrics.p_at_10}</span>
              <span><strong>MAP:</strong> {evalMetrics.map}</span>
              <span className="eval-relevant">Relevant: {evalMetrics.n_relevant}</span>
            </div>
          )}
          <p className="results-count">
            Showing {visibleResults.length} of {results.length} result{results.length > 1 ? "s" : ""}
          </p>
          <div className="results-grid">
            {visibleResults.map((e) => (
              <ResultCard
                key={e.key}
                e={e}
                queryHighlightTerms={queryHighlightTerms}
                isExpanded={!!expandedAbstracts[e.key]}
                relevance={relevanceMap[e.key]}
                onToggleAbstract={toggleAbstract}
                onRelevance={setRelevance}
              />
            ))}
          </div>
          {results.length > visibleCount && (
            <div className="load-more-wrap">
              <button
                type="button"
                className="action-btn load-more-btn"
                onClick={() =>
                  setVisibleCount((c) =>
                    Math.min(c + LOAD_MORE_STEP, results.length)
                  )
                }
              >
                Load more ({results.length - visibleCount} remaining)
              </button>
            </div>
          )}
        </div>
      )}
    </div>
  )
}

export default App
