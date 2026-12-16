import React from 'react'
import PropTypes from 'prop-types'
import { useDispatch } from 'react-redux'
import { isEmpty } from 'lodash'

import { useConfig, useConfigToggle } from 'rdmo/core/assets/js/hooks'

import { toggleDescendants } from '../../actions/elementActions'
import { getUriPrefixes } from '../../utils/filter'

import { Drop } from '../common/DragAndDrop'
import Dropdown from '../common/Dropdown'
import { FilterString, FilterUriPrefix } from '../common/Filter'
import Question from '../element/Question'
import QuestionSet from '../element/QuestionSet'

const NestedQuestionSet = ({ questionset }) => {
  const dispatch = useDispatch()

  const [filterString, setFilterString] = useConfig('filter.questionset.search', '')
  const [filterUriPrefix, setFilterUriPrefix] = useConfig('filter.questionset.uri_prefix', '')

  const toggleQuestionSets = () => dispatch(toggleDescendants(questionset, 'questionsets'))

  const [displayUriQuestionSets, toggleDisplayUriQuestionSets] = useConfigToggle('display.uri.questionsets', true)
  const [displayUriQuestions, toggleDisplayUriQuestions] = useConfigToggle('display.uri.questions', true)
  const [displayUriAttributes, toggleDisplayUriAttributes] = useConfigToggle('display.uri.attributes', true)
  const [displayUriConditions, toggleDisplayUriConditions] = useConfigToggle('display.uri.conditions', true)
  const [displayUriOptionSets, toggleDisplayUriOptionSets] = useConfigToggle('display.uri.optionsets', true)

  return (
    <div className="card card-tile card-nested">
      <div className="card-sticky">
        <div className="card-header">
          <QuestionSet questionset={questionset} display="plain" backButton={true} />
        </div>

        <div className="card-body">
          <div className="mb-lg-2">
            <div className="row">
              <div className="col-sm-8">
                <FilterString
                  value={filterString} onChange={setFilterString}
                  label={gettext('Filter question sets')} />
              </div>
              <div className="col-sm-4">
                <FilterUriPrefix
                  value={filterUriPrefix} onChange={setFilterUriPrefix}
                  options={getUriPrefixes(questionset.elements)} />
              </div>
            </div>
          </div>
          <div className="d-flex flex-wrap gap-2">
            <Dropdown
              label={gettext('Show URIs')} autoClose="outside"
              items={
                [
                  {
                    label: gettext('Question sets'), active: displayUriQuestionSets,
                    onClick: toggleDisplayUriQuestionSets
                  },
                  { label: gettext('Questions'), active: displayUriQuestions, onClick: toggleDisplayUriQuestions },
                  { label: gettext('Attributes'), active: displayUriAttributes, onClick: toggleDisplayUriAttributes },
                  { label: gettext('Conditions'), active: displayUriConditions, onClick: toggleDisplayUriConditions },
                  { label: gettext('Option sets'), active: displayUriOptionSets, onClick: toggleDisplayUriOptionSets }
                ]
              } />
            <Dropdown
              label={gettext('Toggle elements')}
              items={
                [
                  { label: gettext('Question sets'), onClick: toggleQuestionSets }
                ]
              } />
          </div>
        </div>
      </div>

        <div className="card-body border-top pt-0">
          {
            !isEmpty(questionset.elements) &&
            <Drop element={questionset.elements[0]} indent={1} mode="before" />
          }
          {
            questionset.elements.map((element, index) => {
              if (element.model == 'questions.questionset') {
                return (
                  <QuestionSet
                    key={index} questionset={element} parent={{ questionset }}
                    display="nested" filter="questionset" indent={1} />
                )
              } else {
                return (
                  <Question
                    key={index} question={element} parent={{ questionset }}
                    display="nested" filter="questionset" indent={1} />
                )
              }
            })
          }
        </div>
      </div>
    </>
  )
}

NestedQuestionSet.propTypes = {
  questionset: PropTypes.object.isRequired,
}

export default NestedQuestionSet
