import { describe, expect, it } from 'vitest'
import { outputsEqual } from './compare'
import { camel, lockDownWorker } from './protocol'
import { type RunOutcome, formatArgs, summarize } from './runner'

describe('outputsEqual (matches backend rules)', () => {
  it('compares exactly, unordered and as floats', () => {
    expect(outputsEqual('exact', [1, 2], [1, 2])).toBe(true)
    expect(outputsEqual('exact', [1, 2], [2, 1])).toBe(false)
    expect(outputsEqual('exact', 2, 2.0)).toBe(true)
    expect(outputsEqual('unordered', ['b', 'a'], ['a', 'b'])).toBe(true)
    expect(outputsEqual('unordered', ['a', 'a'], ['a', 'b'])).toBe(false)
    expect(outputsEqual('unordered', [[1, 2], [3]], [[3], [1, 2]])).toBe(true)
    expect(outputsEqual('float', 2.5, 2.5000000001)).toBe(true)
    expect(outputsEqual('float', 2.5, 2.6)).toBe(false)
    expect(outputsEqual('float', 1, 'x')).toBe(false)
  })
})

describe('helpers', () => {
  it('camelCases and formats args', () => {
    expect(camel('two_sum')).toBe('twoSum')
    expect(camel('rate_limit_x')).toBe('rateLimitX')
    expect(formatArgs(['nums', 'k'], [[1, 2], 3])).toBe('nums = [1,2], k = 3')
  })

  it('summarizes failures for the interviewer', () => {
    const run: RunOutcome = {
      language: 'python',
      passed: 1,
      total: 3,
      tests: [
        { ok: true, got: 1, ms: 1, passed: true, input: 'a = 1', expected: '1', gotText: '1', visible: true },
        { ok: true, got: 3, ms: 1, passed: false, input: 'a = 2', expected: '2', gotText: '3', visible: false },
        { ok: false, error: 'ZeroDivisionError: division by zero (line 3)', ms: 1, passed: false,
          input: 'a = 0', expected: '0', gotText: '', visible: false },
      ],
    } // prettier-ignore
    expect(summarize(run)).toEqual({
      language: 'python',
      passed: 1,
      total: 3,
      failures: [
        { input: 'a = 2', expected: '2', got: '3', error: '' },
        { input: 'a = 0', expected: '0', got: '', error: 'ZeroDivisionError: division by zero (line 3)' },
      ],
    })
    expect(summarize({ ...run, tests: [], fatal: 'SyntaxError' }).failures[0].error).toBe('SyntaxError')
  })

  it('locks down network APIs', () => {
    const proto = { fetch: () => 'net' }
    const scope = Object.create(proto) as Record<string, unknown>
    scope.XMLHttpRequest = class {}
    lockDownWorker(scope)
    expect(scope.fetch).toBeUndefined()
    expect(scope.XMLHttpRequest).toBeUndefined()
    expect(() => {
      'use strict'
      scope.fetch = () => 'again'
    }).toThrow()
  })
})
