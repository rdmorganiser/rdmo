import React from 'react'
import PropTypes from 'prop-types'
import { useDispatch, useSelector } from 'react-redux'

import Html from 'rdmo/core/assets/js/components/Html'

import { fetchElement } from '../../actions/elementActions'
import useBool from '../../hooks/useBool'
import { buildPath } from '../../utils/location'

import { CodeLink, ExtendLink } from '../common/Links'

const ConditionInfo = ({ condition }) => {
  const dispatch = useDispatch()

  const elements = useSelector((state) => state.elements)

  const [extendOptionSets, toggleOptionSets] = useBool(false)
  const [extendPages, togglePages] = useBool(false)
  const [extendQuestionSets, toggleQuestionSets] = useBool(false)
  const [extendQuestions, toggleQuestion] = useBool(false)
  const [extendTasks, toggleTasks] = useBool(false)

  const optionsets = elements.optionsets.filter(e => condition.optionsets.includes(e.id))
  const pages = elements.pages.filter(e => condition.pages.includes(e.id))
  const questionsets = elements.questionsets.filter(e => condition.questionsets.includes(e.id))
  const questions = elements.questions.filter(e => condition.questions.includes(e.id))
  const tasks = elements.tasks.filter(e => condition.tasks.includes(e.id))

  const fetchOptionSet = (optionset) => dispatch(fetchElement('optionsets', optionset.id))
  const fetchPage = (page) => dispatch(fetchElement('pages', page.id))
  const fetchQuestionSet = (questionset) => dispatch(fetchElement('questionsets', questionset.id))
  const fetchQuestion = (question) => dispatch(fetchElement('questions', question.id))
  const fetchTask = (task) => dispatch(fetchElement('tasks', task.id))

  return (
    <div className="mb-2">
      <p className="mb-1">
        <Html html={
          interpolate(ngettext(
            'This condition is used for <b>one option set</b>.',
            'This condition is used for <b>%s option sets</b>.',
            optionsets.length), [optionsets.length])
        } />
        {optionsets.length > 0 && <ExtendLink extend={extendOptionSets} onClick={toggleOptionSets} />}
      </p>
      {
        extendOptionSets && optionsets.map((optionset, index) => (
          <p className="mb-1" key={index}>
            <CodeLink
              type="options" uri={optionset.uri} href={buildPath('optionsets', optionset.id)}
              onClick={() => fetchOptionSet(optionset)} />
          </p>
        ))
      }
      <p className="mb-1">
        <Html html={
          interpolate(ngettext(
            'This condition is used for <b>one page</b>.',
            'This condition is used for <b>%s pages</b>.',
            pages.length), [pages.length])
        } />
        {pages.length > 0 && <ExtendLink extend={extendPages} onClick={togglePages} />}
      </p>
      {
        extendPages && pages.map((page, index) => (
          <p className="mb-1" key={index}>
            <CodeLink
              type="questions" uri={page.uri} href={buildPath('pages', page.id)}
              onClick={() => fetchPage(page)} />
          </p>
        ))
      }
      <p className="mb-1">
        <Html html={
          interpolate(ngettext(
            'This condition is used for <b>one question set</b>.',
            'This condition is used for <b>%s question sets</b>.',
            questionsets.length), [questionsets.length])
        } />
        {questionsets.length > 0 && <ExtendLink extend={extendQuestionSets} onClick={toggleQuestionSets} />}
      </p>
      {
        extendQuestionSets && questionsets.map((questionset, index) => (
          <p className="mb-1" key={index}>
            <CodeLink
              type="questions" uri={questionset.uri} href={buildPath('questionsets', questionset.id)}
              onClick={() => fetchQuestionSet(questionset)} />
          </p>
        ))
      }
      <p className="mb-1">
        <Html html={
          interpolate(ngettext(
            'This condition is used for <b>one question</b>.',
            'This condition is used for <b>%s questions</b>.',
            questions.length), [questions.length])
        } />
        {questions.length > 0 && <ExtendLink extend={extendQuestions} onClick={toggleQuestion} />}
      </p>
      {
        extendQuestions && questions.map((question, index) => (
          <p className="mb-1" key={index}>
            <CodeLink
              type="questions" uri={question.uri} href={buildPath('questions', question.id)}
              onClick={() => fetchQuestion(question)} />
          </p>
        ))
      }
      <p className="mb-1">
        <Html html={
          interpolate(ngettext(
            'This condition is used for <b>one task</b>.',
            'This condition is used for <b>%s tasks</b>.',
            tasks.length), [tasks.length])
        } />
        {tasks.length > 0 && <ExtendLink extend={extendTasks} onClick={toggleTasks} />}
      </p>
      {
        extendTasks && tasks.map((task, index) => (
          <p className="mb-1" key={index}>
            <CodeLink
              type="tasks" uri={task.uri} href={buildPath('tasks', task.id)}
              onClick={() => fetchTask(task)} />
          </p>
        ))
      }
    </div>
  )
}

ConditionInfo.propTypes = {
  condition: PropTypes.object.isRequired
}

export default ConditionInfo
