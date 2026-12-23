import React from 'react'
import { useDispatch, useSelector } from 'react-redux'
import { isEmpty } from 'lodash'

import { useConfig, useConfigToggle } from 'rdmo/core/assets/js/hooks'

import { createElement } from '../../actions/elementActions'
import { getUriPrefixes } from '../../utils/filter'

import { BackButton, NewButton } from '../common/Buttons'
import Dropdown from '../common/Dropdown'
import { FilterSite, FilterString, FilterUriPrefix } from '../common/Filter'
import Question from '../element/Question'

const Questions = () => {
  const dispatch = useDispatch()

  const settings = useSelector((state) => state.settings)
  const sites = useSelector((state) => state.sites)
  const questions = useSelector((state) => state.elements.questions)

  const [filterString, setFilterString] = useConfig('filter.questions.search', '')
  const [filterUriPrefix, setFilterUriPrefix] = useConfig('filter.questions.uri_prefix', '')
  const [filterEditor, setFilterEditor] = useConfig('filter.editors', '')

  const [displayUriQuestions, toggleDisplayUriQuestions] = useConfigToggle('display.uri.questions', true)
  const [displayUriAttributes, toggleDisplayUriAttributes] = useConfigToggle('display.uri.attributes', true)
  const [displayUriConditions, toggleDisplayUriConditions] = useConfigToggle('display.uri.conditions', true)
  const [displayUriOptionSets, toggleDisplayUriOptionSets] = useConfigToggle('display.uri.optionsets', true)


  const createQuestion = () => dispatch(createElement('questions'))

  return (
    <div className="card card-tile">
      <div className="card-sticky">
        <div className="card-header">
          <div className="d-flex flex-column flex-sm-row align-items-sm-center gap-2">
            <strong className="flex-grow-1 text-center text-sm-start">{gettext('Questions')}</strong>
            <BackButton />
            <NewButton onClick={createQuestion} />
          </div>
        </div>

        <div className="card-body">
          <div className="mb-lg-2">
            <div className="row">
              <div className={settings.multisite ? 'col-sm-6' : 'col-sm-8'}>
                <FilterString
                  value={filterString} onChange={setFilterString}
                  label={gettext('Filter questions')} />
              </div>
              <div className="col-sm-4">
                <FilterUriPrefix
                  value={filterUriPrefix} onChange={setFilterUriPrefix}
                  options={getUriPrefixes(questions)} />
              </div>
              {
                settings.multisite && (
                  <div className="col-sm-2">
                    <FilterSite
                      value={filterEditor} onChange={setFilterEditor}
                      options={sites} label={gettext('Filter by editors')} allLabel={gettext('All editors')} />
                  </div>
                )
              }
            </div>
          </div>
          <Dropdown
            label={gettext('Show URIs')} autoClose="outside"
            items={
              [
                { label: gettext('Questions'), active: displayUriQuestions, onClick: toggleDisplayUriQuestions },
                { label: gettext('Attributes'), active: displayUriAttributes, onClick: toggleDisplayUriAttributes },
                { label: gettext('Conditions'), active: displayUriConditions, onClick: toggleDisplayUriConditions },
                { label: gettext('Option sets'), active: displayUriOptionSets, onClick: toggleDisplayUriOptionSets }
              ]
            } />
        </div>
      </div>
      {
        !isEmpty(questions) && (
          <ul className="list-group list-group-flush border-top">
            {
              questions.map((question, index) => (
                <Question
                  key={index} question={question}
                  filter="questions" filterEditors={true} />
              ))
            }
          </ul>
        )
      }
    </div>
  )
}

export default Questions
