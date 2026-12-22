const WEEKDAYS = ['一', '二', '三', '四', '五', '六', '日']
const WEEKDAY_EN = ['SUNDAY', 'MONDAY', 'TUESDAY', 'WEDNESDAY', 'THURSDAY', 'FRIDAY', 'SATURDAY']
const API = 'http://127.0.0.1:8765/api/v1'
const READ_MESSAGE_KEY = 'desktopticker.readMessageIds'
const INBOX_MESSAGES = [
  { id: 'demo-daily-report', time: '09:30', content: '日报可以开始整理了' },
  { id: 'demo-plugin-review', time: '11:00', content: '桌面插件方案等你复盘' },
  { id: 'demo-water', time: '现在', content: '喝口水，再继续下一项' }
]

const state = {
  pending: 0,
  messages: 0,
  view: 'week',
  selected: '',
  today: '',
  reminders: [],
  recurring: [],
  readMessageIds: []
}

const kernelClient = {
  async request(path, options) {
    const response = await fetch(`${API}${path}`, { headers: { 'Content-Type': 'application/json' }, ...options })
    if (!response.ok) throw new Error(await response.text())
    return response.json()
  },
  getQuote() { return this.request('/quotes') },
  getReminders() { return this.request('/reminders') },
  getRecurring() { return this.request('/recurring') },
  addReminder(payload) { return this.request('/reminders', { method: 'POST', body: JSON.stringify(payload) }) },
  completeReminder(id) { return this.request(`/reminders/${id}/complete`, { method: 'POST' }) },
  getJournal(date) { return this.request(`/journal?date=${date}`) },
  saveJournal(date, content) { return this.request('/journal', { method: 'PUT', body: JSON.stringify({ date, content }) }) },
  appendNote(date, text) { return this.request('/journal/append', { method: 'POST', body: JSON.stringify({ date, text }) }) }
}

const $ = selector => document.querySelector(selector)
const $$ = selector => [...document.querySelectorAll(selector)]

function pad(value) { return String(value).padStart(2, '0') }
function ymd(date) { return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}` }
function parseYmd(iso) { const [year, month, day] = iso.split('-').map(Number); return new Date(year, month - 1, day) }
function todayIso() { return ymd(new Date()) }
function addDays(iso, days) { const date = parseYmd(iso); date.setDate(date.getDate() + days); return ymd(date) }
function addMonths(iso, months) {
  const date = parseYmd(iso)
  const day = date.getDate()
  date.setDate(1)
  date.setMonth(date.getMonth() + months)
  const last = new Date(date.getFullYear(), date.getMonth() + 1, 0).getDate()
  date.setDate(Math.min(day, last))
  return ymd(date)
}
function startOfWeek(iso) {
  const date = parseYmd(iso)
  const offset = (date.getDay() + 6) % 7
  date.setDate(date.getDate() - offset)
  return ymd(date)
}
function mondayIndex(iso) { return (parseYmd(iso).getDay() + 6) % 7 }
function formatMonthTitle(iso) {
  const date = parseYmd(iso)
  return `${date.getFullYear()} 年 ${pad(date.getMonth() + 1)} 月`
}
function formatDayTitle(iso) {
  const date = parseYmd(iso)
  return `${date.getFullYear()}年${date.getMonth() + 1}月${date.getDate()}日 周${WEEKDAYS[mondayIndex(iso)]}`
}
function formatShort(iso) {
  const date = parseYmd(iso)
  return `${date.getMonth() + 1}/${date.getDate()}`
}
function dueDate(value) {
  if (!value) return ''
  const parsed = new Date(value)
  if (Number.isNaN(parsed.getTime())) return String(value).slice(0, 10)
  return ymd(parsed)
}
function dueTime(value) {
  if (!value) return '待办'
  const parsed = new Date(value)
  if (Number.isNaN(parsed.getTime())) return '待办'
  return `${pad(parsed.getHours())}:${pad(parsed.getMinutes())}`
}
function nextHourTime() {
  const now = new Date()
  now.setMinutes(0, 0, 0)
  now.setHours(now.getHours() + 1)
  return `${pad(now.getHours())}:${pad(now.getMinutes())}`
}

function showToast(message) {
  const toast = $('#toast')
  toast.textContent = message
  toast.classList.add('is-visible')
  clearTimeout(showToast.timer)
  showToast.timer = setTimeout(() => toast.classList.remove('is-visible'), 2400)
}
function setBubble(title, copy) {
  $('#bubble-title').textContent = title
  $('#bubble-copy').textContent = copy
}
function openChat() {
  const modal = $('#chat-modal')
  modal.classList.add('is-open')
  modal.setAttribute('aria-hidden', 'false')
  $('#chat-input').focus()
}
function closeChat() {
  const modal = $('#chat-modal')
  modal.classList.remove('is-open')
  modal.setAttribute('aria-hidden', 'true')
}
function appendChatMessage(text, role) {
  const item = document.createElement('div')
  item.className = `chat-message ${role}`
  item.textContent = text
  $('#chat-thread').append(item)
  item.scrollIntoView({ block: 'end' })
}

function reminderEventsOn(iso) {
  return state.reminders
    .filter(item => dueDate(item.due_at) === iso)
    .map(item => ({
      id: item.id,
      kind: 'once',
      date: iso,
      time: dueTime(item.due_at),
      sort: dueTime(item.due_at),
      title: item.title,
      note: item.note || '提醒事项'
    }))
}

function recurringEventsOn(iso) {
  const weekday = mondayIndex(iso)
  return state.recurring.filter(item => item.enabled).flatMap(item => {
    if (item.every === 'half_hour') {
      return [{ id: item.id, kind: 'recurring', date: iso, time: '周期', sort: '00:00', title: item.title, note: item.schedule || '整点与半点' }]
    }
    if (item.every === 'hour') {
      return [{ id: item.id, kind: 'recurring', date: iso, time: `每时:${pad(item.minute)}`, sort: `00:${pad(item.minute)}`, title: item.title, note: item.schedule || '每小时提醒' }]
    }
    if (item.every === 'day') {
      const time = `${pad(item.hour)}:${pad(item.minute)}`
      return [{ id: item.id, kind: 'recurring', date: iso, time, sort: time, title: item.title, note: item.schedule || item.text || '每天提醒' }]
    }
    if (item.every === 'week' && item.weekday === weekday) {
      const time = `${pad(item.hour)}:${pad(item.minute)}`
      return [{ id: item.id, kind: 'recurring', date: iso, time, sort: time, title: item.title, note: item.schedule || item.text || '每周提醒' }]
    }
    return []
  })
}

function eventsOn(iso) {
  return [...reminderEventsOn(iso), ...recurringEventsOn(iso)].sort((a, b) => a.sort.localeCompare(b.sort) || a.title.localeCompare(b.title, 'zh-CN'))
}

function isDenseRecurring(item) {
  return item && (item.every === 'half_hour' || item.every === 'hour')
}

function sparseEventsOn(iso) {
  return eventsOn(iso).filter(event => {
    if (event.kind !== 'recurring') return true
    return !isDenseRecurring(state.recurring.find(item => item.id === event.id))
  })
}

function denseEventsOn(iso) {
  return eventsOn(iso).filter(event => event.kind === 'recurring' && isDenseRecurring(state.recurring.find(item => item.id === event.id)))
}

function visibleDates() {
  if (state.view === 'week') return Array.from({ length: 7 }, (_, index) => addDays(startOfWeek(state.selected), index))
  if (state.view === 'month') {
    const cursor = parseYmd(state.selected)
    const first = new Date(cursor.getFullYear(), cursor.getMonth(), 1)
    const last = new Date(cursor.getFullYear(), cursor.getMonth() + 1, 0).getDate()
    return Array.from({ length: last }, (_, index) => ymd(new Date(first.getFullYear(), first.getMonth(), index + 1)))
  }
  return [state.selected]
}

function monthCells(iso) {
  const date = parseYmd(iso)
  const first = new Date(date.getFullYear(), date.getMonth(), 1)
  const startOffset = (first.getDay() + 6) % 7
  const start = new Date(first)
  start.setDate(1 - startOffset)
  return Array.from({ length: 42 }, (_, index) => {
    const cell = new Date(start)
    cell.setDate(start.getDate() + index)
    return ymd(cell)
  })
}

function renderDashboardDate() {
  const now = new Date()
  $('#dashboard-weekday').textContent = `TODAY · ${WEEKDAY_EN[now.getDay()]}`
  $('#dashboard-date').textContent = `${pad(now.getMonth() + 1)} / ${pad(now.getDate())}`
  renderJournalLabel()
}

function renderJournalLabel(note) {
  const journalLabel = $('#journal-file-label')
  if (!journalLabel) return
  const fileName = `${(note && note.date) || todayIso()}.md`
  if (!note) {
    journalLabel.textContent = `Obsidian · 1.Everyday/${fileName}`
    return
  }
  const folder = String(note.path || '').split('/').filter(Boolean).slice(-2, -1)[0] || '1.Everyday'
  journalLabel.textContent = `${note.storage_label || 'Obsidian'} · ${folder}/${fileName}`
}

function eventHour(event) {
  const match = String(event.sort || '').match(/^(\d{2}):(\d{2})$/)
  if (!match) return null
  return { hour: Number(match[1]), minute: Number(match[2]) }
}

function timelineHours(iso) {
  const hours = sparseEventsOn(iso).map(eventHour).filter(Boolean).map(item => item.hour)
  let start = 8
  let end = 21
  hours.forEach(hour => {
    start = Math.min(start, hour)
    end = Math.max(end, hour)
  })
  if (iso === state.today) {
    const nowHour = new Date().getHours()
    start = Math.min(start, nowHour)
    end = Math.max(end, nowHour)
  }
  return { start: Math.max(0, start), end: Math.min(23, end) }
}

function renderDayTimeline() {
  const root = $('#day-timeline')
  root.innerHTML = ''
  const dense = denseEventsOn(state.selected)
  const timed = sparseEventsOn(state.selected)
  if (dense.length) {
    const band = document.createElement('div')
    band.className = 'timeline-allday'
    dense.forEach(event => band.append(createScheduleItem(event, false)))
    root.append(band)
  }
  const { start, end } = timelineHours(state.selected)
  const now = new Date()
  const showNow = state.selected === state.today
  for (let hour = start; hour <= end; hour += 1) {
    const row = document.createElement('div')
    row.className = 'timeline-row'
    const label = document.createElement('span')
    label.className = 'timeline-hour'
    label.textContent = `${pad(hour)}:00`
    const slot = document.createElement('div')
    slot.className = 'timeline-slot'
    timed.filter(event => eventHour(event)?.hour === hour).forEach((event, index) => {
      slot.append(createScheduleItem(event, index === 0 && hour === (timed[0] ? eventHour(timed[0])?.hour : hour)))
    })
    if (showNow && now.getHours() === hour) {
      const marker = document.createElement('div')
      marker.className = 'timeline-now'
      marker.style.top = `${Math.round((now.getMinutes() / 60) * 100)}%`
      marker.innerHTML = `<i></i><span>现在 ${pad(now.getHours())}:${pad(now.getMinutes())}</span>`
      slot.append(marker)
      row.classList.add('is-now')
    }
    row.append(label, slot)
    root.append(row)
  }
  if (!timed.length && !dense.length) {
    root.insertAdjacentHTML('beforeend', `<div class="rail-footnote">${state.selected === state.today ? '今天暂无提醒' : '这一天还没有安排'}</div>`)
  }
}

function renderCalendar() {
  const title = $('#calendar-title')
  const weekdays = $('#calendar-weekdays')
  const grid = $('#calendar-grid')
  const strip = $('#week-strip')
  const timeline = $('#day-timeline')
  const card = $('.calendar-card')
  const jump = $('.today-jump')
  jump.hidden = state.selected === state.today && (state.view !== 'month' || state.selected.slice(0, 7) === state.today.slice(0, 7))
  timeline.hidden = true
  strip.hidden = true
  weekdays.hidden = true
  grid.hidden = true

  if (state.view === 'day') {
    card.setAttribute('aria-label', '当日时间轴')
    title.textContent = formatDayTitle(state.selected)
    timeline.hidden = false
    renderDayTimeline()
    return
  }

  if (state.view === 'week') {
    card.setAttribute('aria-label', '本周日期')
    const start = startOfWeek(state.selected)
    const end = addDays(start, 6)
    title.textContent = `${formatShort(start)} – ${formatShort(end)}`
    strip.hidden = false
    strip.innerHTML = ''
    visibleDates().forEach(iso => {
      const button = document.createElement('button')
      button.type = 'button'
      button.className = 'week-day'
      button.dataset.date = iso
      if (iso === state.today) button.classList.add('today')
      if (iso === state.selected) button.classList.add('is-selected')
      const count = sparseEventsOn(iso).length
      button.innerHTML = `<small>周${WEEKDAYS[mondayIndex(iso)]}</small><strong>${parseYmd(iso).getDate()}</strong><em>${count ? `${count} 项` : '—'}</em>`
      strip.append(button)
    })
    return
  }

  card.setAttribute('aria-label', '日历')
  title.textContent = formatMonthTitle(state.selected)
  weekdays.hidden = false
  grid.hidden = false
  grid.innerHTML = ''
  const month = state.selected.slice(0, 7)
  monthCells(state.selected).forEach(iso => {
    const button = document.createElement('button')
    button.type = 'button'
    button.className = 'cal-day'
    button.dataset.date = iso
    button.textContent = String(parseYmd(iso).getDate())
    if (iso.slice(0, 7) !== month) button.classList.add('muted')
    if (iso === state.today) button.classList.add('today')
    if (iso === state.selected) button.classList.add('is-selected')
    if (sparseEventsOn(iso).length) button.classList.add('has-event')
    grid.append(button)
  })
}

function createScheduleItem(event, next) {
  const article = document.createElement('article')
  article.className = `schedule-item${next ? ' is-next' : ''}${event.kind === 'recurring' ? ' is-recurring' : ''}`
  const main = document.createElement('button')
  main.type = 'button'
  main.className = 'schedule-main'
  main.dataset.action = 'schedule-item'
  main.innerHTML = `<span class="schedule-time"></span><span><strong></strong><small></small></span>`
  main.querySelector('.schedule-time').textContent = event.time
  main.querySelector('strong').textContent = event.title
  main.querySelector('small').textContent = event.note
  article.append(main)
  if (event.kind === 'once') {
    const done = document.createElement('button')
    done.type = 'button'
    done.className = 'schedule-complete'
    done.dataset.action = 'complete-schedule'
    done.dataset.id = event.id
    done.textContent = '完成'
    article.append(done)
  } else {
    const mark = document.createElement('span')
    mark.className = 'schedule-dot'
    article.append(mark)
  }
  return article
}

function renderScheduleList() {
  const list = $('.schedule-list')
  const items = $('#schedule-items')
  const label = $('#schedule-label')
  const count = $('#schedule-count')
  items.innerHTML = ''
  if (state.view === 'day') {
    list.hidden = true
    return
  }
  list.hidden = false

  if (state.view === 'week') {
    const dates = visibleDates()
    const dense = denseEventsOn(state.selected)
    const sparseTotal = dates.reduce((sum, iso) => sum + sparseEventsOn(iso).length, 0)
    const total = sparseTotal + dense.length
    label.textContent = '本周安排'
    count.textContent = `${total} 项`
    if (!total) {
      items.innerHTML = '<div class="rail-footnote">这周还没有安排</div>'
      return
    }
    if (dense.length) {
      const group = document.createElement('div')
      group.className = 'schedule-group'
      const heading = document.createElement('div')
      heading.className = 'schedule-group-title'
      heading.textContent = '本周周期提醒'
      group.append(heading)
      dense.forEach(event => group.append(createScheduleItem(event, false)))
      items.append(group)
    }
    dates.forEach(iso => {
      const dayEvents = sparseEventsOn(iso)
      if (!dayEvents.length) return
      const group = document.createElement('div')
      group.className = 'schedule-group'
      const heading = document.createElement('button')
      heading.type = 'button'
      heading.className = 'schedule-group-title'
      heading.dataset.date = iso
      heading.textContent = `${formatShort(iso)} 周${WEEKDAYS[mondayIndex(iso)]}${iso === state.today ? ' · 今天' : ''}`
      group.append(heading)
      dayEvents.forEach((event, index) => group.append(createScheduleItem(event, iso === state.selected && index === 0)))
      items.append(group)
    })
    return
  }

  const dayEvents = eventsOn(state.selected)
  if (state.view === 'month') {
    const monthTotal = visibleDates().reduce((sum, iso) => sum + sparseEventsOn(iso).length, 0)
    label.textContent = `${formatShort(state.selected)} 安排 · 本月 ${monthTotal} 项`
  } else {
    label.textContent = state.selected === state.today ? '今日安排' : `${formatShort(state.selected)} 安排`
  }
  count.textContent = `${dayEvents.length} 项`
  if (!dayEvents.length) {
    items.innerHTML = `<div class="rail-footnote">${state.selected === state.today ? '今天暂无提醒' : '这一天还没有安排'}</div>`
    return
  }
  dayEvents.forEach((event, index) => items.append(createScheduleItem(event, index === 0)))
}

function renderSchedule() {
  renderCalendar()
  renderScheduleList()
}

function setView(view) {
  state.view = view
  $$('.view-tab').forEach(tab => {
    const active = tab.dataset.view === view
    tab.classList.toggle('is-active', active)
    tab.setAttribute('aria-selected', active ? 'true' : 'false')
  })
  renderSchedule()
}

function selectDate(iso) {
  state.selected = iso
  renderSchedule()
}

function shiftPeriod(direction) {
  if (state.view === 'day') state.selected = addDays(state.selected, direction)
  else if (state.view === 'week') state.selected = addDays(state.selected, direction * 7)
  else state.selected = addMonths(state.selected, direction)
  renderSchedule()
}

function openComposer() {
  const form = $('#schedule-composer')
  form.hidden = false
  $('#schedule-title').value = ''
  $('#schedule-note').value = ''
  $('#schedule-date').value = state.selected
  $('#schedule-time').value = nextHourTime()
  $('#schedule-title').focus()
}

function closeComposer() {
  $('#schedule-composer').hidden = true
}

function loadReadMessageIds() {
  try {
    const raw = JSON.parse(localStorage.getItem(READ_MESSAGE_KEY) || '[]')
    return Array.isArray(raw) ? raw.filter(id => typeof id === 'string') : []
  } catch {
    return []
  }
}

function saveReadMessageIds(ids) {
  localStorage.setItem(READ_MESSAGE_KEY, JSON.stringify(ids))
}

function unreadMessages() {
  const read = new Set(state.readMessageIds)
  return INBOX_MESSAGES.filter(item => !read.has(item.id))
}

function renderMessages() {
  const list = $('#message-list')
  if (!list) return
  const unread = unreadMessages()
  state.messages = unread.length
  $('#message-count').textContent = String(unread.length)
  list.innerHTML = ''
  if (!unread.length) {
    list.innerHTML = '<div class="message-empty">暂无未读消息</div>'
    return
  }
  unread.forEach((item, index) => {
    const row = document.createElement('div')
    row.className = `message-row${index === 0 ? ' is-highlighted' : ''}`
    row.dataset.action = 'latest-message'
    row.dataset.id = item.id
    row.innerHTML = '<span class="message-time"></span><span class="message-content"></span><span class="message-arrow">→</span>'
    row.querySelector('.message-time').textContent = item.time
    row.querySelector('.message-content').textContent = item.content
    list.append(row)
  })
}

function markMessageRead(id) {
  if (!id || state.readMessageIds.includes(id)) return
  state.readMessageIds = [...state.readMessageIds, id]
  saveReadMessageIds(state.readMessageIds)
  renderMessages()
  showToast('已标记为已读')
}

async function refreshSchedule() {
  const [reminders, recurring] = await Promise.all([kernelClient.getReminders(), kernelClient.getRecurring()])
  state.reminders = reminders
  state.recurring = recurring
  state.pending = reminders.length
  $('#pending-count').textContent = state.pending
  renderSchedule()
}

async function saveSchedule(event) {
  event.preventDefault()
  const title = $('#schedule-title').value.trim()
  const date = $('#schedule-date').value
  const time = $('#schedule-time').value
  const note = $('#schedule-note').value.trim()
  if (!title || !date || !time) return showToast('请填写标题、日期和时间')
  try {
    await kernelClient.addReminder({ title, due_at: `${date}T${time}:00`, note })
    closeComposer()
    state.selected = date
    await refreshSchedule()
    showToast('安排已写入日程')
    setBubble(title, `${date} ${time} 我会按时提醒你。`)
  } catch {
    showToast('安排保存失败')
  }
}

async function completeSchedule(id) {
  try {
    await kernelClient.completeReminder(id)
    await refreshSchedule()
    showToast('已完成一项安排')
    setBubble('这项安排完成了', '可以继续看下一项。')
  } catch {
    showToast('完成失败，请确认服务已更新')
  }
}

async function saveJournal() {
  try {
    const saved = await kernelClient.saveJournal(todayIso(), $('#journal-editor').value)
    renderJournalLabel(saved)
    showToast('今日记事已保存')
    setBubble('记事已经保存', '你可以继续处理下一项安排。')
  } catch {
    showToast('记事保存失败')
  }
}

async function addQuickNote() {
  const input = $('#quick-note')
  const note = input.value.trim()
  if (!note) return showToast('先写下一句话吧')
  try {
    const saved = await kernelClient.appendNote(todayIso(), note)
    input.value = ''
    $('#journal-editor').value = saved.content || ''
    renderJournalLabel(saved)
    showToast('已写入今天的随手记')
  } catch {
    showToast('记事写入失败')
  }
}

function escapeHtml(value) {
  return String(value).replace(/[&<>"']/g, char => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[char]))
}

function formatPrice(value) {
  return Number(value).toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
}

function formatSigned(value, digits = 2) {
  const number = Number(value) || 0
  const abs = Math.abs(number).toFixed(digits)
  if (number > 0) return `+${abs}`
  if (number < 0) return `−${abs}`
  return abs
}

function renderQuote(quote) {
  const change = Number(quote.change) || 0
  const changePct = Number(quote.change_pct) || 0
  const down = change < 0 || changePct < 0
  $('#market-name').textContent = quote.name || quote.title || '仿真盘'
  $('#market-price').textContent = formatPrice(quote.price)
  $('#market-change').innerHTML = `<span>${down ? '▼' : '▲'}</span> ${formatSigned(change)} · ${formatSigned(changePct)}%`
  const trend = $('#market-trend')
  trend.textContent = down ? '↘' : '↗'
  trend.classList.toggle('trend-up', !down)
  trend.classList.toggle('trend-down', down)
  const list = $('#stock-list')
  const stocks = Array.isArray(quote.stocks) ? quote.stocks.slice(0, 3) : []
  if (!stocks.length) {
    list.innerHTML = '<div class="stock-empty">暂无个股</div>'
    return
  }
  list.innerHTML = stocks.map(stock => {
    const pct = Number(stock.change_pct) || 0
    const tone = pct > 0 ? 'is-up' : (pct < 0 ? 'is-down' : '')
    return `<div class="stock-row"><span class="stock-name">${escapeHtml(stock.name || stock.symbol)}</span><span class="stock-meta"><span class="stock-price">${formatPrice(stock.price)}</span><span class="stock-change ${tone}">${formatSigned(pct)}%</span></span></div>`
  }).join('')
}

async function loadDashboard() {
  renderDashboardDate()
  try {
    const [quote, journal] = await Promise.all([
      kernelClient.getQuote(),
      kernelClient.getJournal(todayIso())
    ])
    renderQuote(quote)
    $('#journal-editor').value = journal.content || ''
    renderJournalLabel(journal)
  } catch {
    showToast('业务服务连接失败')
  }
  try {
    await refreshSchedule()
  } catch {
    showToast('日程读取失败')
    renderSchedule()
  }
}

function bindInteractions() {
  document.addEventListener('click', event => {
    const viewTab = event.target.closest('.view-tab')
    if (viewTab) {
      setView(viewTab.dataset.view)
      return
    }
    const dateTarget = event.target.closest('[data-date]')
    if (dateTarget) {
      selectDate(dateTarget.dataset.date)
      return
    }
    const target = event.target.closest('[data-action]')
    if (!target) return
    const action = target.dataset.action
    if (action === 'chat') openChat()
    if (action === 'close-chat') closeChat()
    if (action === 'minimize') window.desktopTicker?.minimize()
    if (action === 'close') window.desktopTicker?.close()
    if (action === 'save-journal') saveJournal()
    if (action === 'quick-note') addQuickNote()
    if (action === 'water') showToast('喝水提醒已记录')
    if (action === 'bubble-primary') showToast('已完成一项安排')
    if (action === 'dismiss-bubble') $('#butler-bubble').style.display = 'none'
    if (action === 'add-schedule') openComposer()
    if (action === 'cancel-schedule') closeComposer()
    if (action === 'previous-period') shiftPeriod(-1)
    if (action === 'next-period') shiftPeriod(1)
    if (action === 'jump-today') selectDate(state.today)
    if (action === 'complete-schedule') completeSchedule(target.dataset.id)
    if (action === 'schedule-item') {
      $$('.schedule-item').forEach(item => item.classList.remove('is-next'))
      target.closest('.schedule-item')?.classList.add('is-next')
      setBubble(target.querySelector('strong').textContent, target.querySelector('small').textContent)
    }
    if (action === 'latest-message') markMessageRead(target.dataset.id)
  })
  $('#schedule-composer').addEventListener('submit', saveSchedule)
  $('#chat-form').addEventListener('submit', event => {
    event.preventDefault()
    const input = $('#chat-input')
    const text = input.value.trim()
    if (!text) return
    appendChatMessage(text, 'user')
    input.value = ''
    appendChatMessage('收到，我会把它放进今天的工作台。', 'assistant')
  })
  $('#chat-modal').addEventListener('click', event => { if (event.target.id === 'chat-modal') closeChat() })
  $('#quick-note').addEventListener('keydown', event => { if (event.key === 'Enter') addQuickNote() })
}

async function init() {
  state.today = todayIso()
  state.selected = state.today
  state.readMessageIds = loadReadMessageIds()
  bindInteractions()
  renderDashboardDate()
  renderMessages()
  setView(state.view)
  await loadDashboard()
}

init()
