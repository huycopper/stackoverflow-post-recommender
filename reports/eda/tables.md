# Tables generated from the data of the run

Source: `cleaning_stats.json` (run finished 2026-11-25T04:06:51+00:00).

## Rows through each cleaning step

| Entity | Step | In | Out | Removed | Removed / in |
|---|---|---|---|---|---|
| question | Remove repeated records | 641,027 | 311,963 | 329,064 | 51.33% |
| question | Normalize (drop invalid rows) | 311,963 | 311,962 | 1 | 0.00% |
| answer | Remove repeated records | 664,072 | 664,067 | 5 | 0.00% |
| answer | Normalize (drop invalid rows) | 664,067 | 664,067 | 0 | 0.00% |
| comment | Remove repeated records | 1,779,551 | 1,776,601 | 2,950 | 0.17% |
| comment | Normalize (drop invalid rows) | 1,776,601 | 1,768,753 | 7,848 | 0.44% |
| question | Quality filter | 311,962 | 310,722 | 1,240 | 0.40% |
| answer | Drop orphan rows | 664,067 | 661,846 | 2,221 | 0.33% |
| comment | Drop answer-leaking comments | 1,768,753 | 1,722,036 | 46,717 | 2.64% |
| comment | Drop repeated comments in a post | 1,722,036 | 1,721,667 | 369 | 0.02% |
| comment | Drop orphan rows | 1,721,667 | 1,714,387 | 7,280 | 0.42% |


## Row-level operations: modified, flagged, dropped

| Operation | Entity | What | Rows |
|---|---|---|---|
| dropped | comment | Comment with only a link (dropped) | 7,848 |
| flagged | comment | Low-information comment (is_low_info) | 39,601 |
| flagged | comment | Author deleted their account | 32,854 |
| flagged | answer | Short body | 29,050 |
| flagged | answer | Body is only code | 13,261 |
| flagged | answer | Author deleted their account | 9,278 |
| flagged | question | Author deleted their account | 7,660 |
| flagged | question | Closed for a reason other than duplicate | 5,161 |
| flagged | question | Body is only code | 373 |
| flagged | question | Short body | 331 |
| modified | comment | Replace links to other posts with [link] | 188,628 |
| modified | answer | Replace links to other posts with [link] | 94,402 |
| modified | question | Replace links to other posts with [link] | 43,735 |
| modified | question | Decode HTML entities in title | 36,399 |
| modified | question | Replace synonym tags | 8,380 |
| modified | question | Remove Possible Duplicate banner from body | 1,207 |


## Comments linking straight to the original (scripts/link_leak.py)

7,027 of 68,265 questions closed as duplicates (10.3%) have a comment linking to their own original.

| Raw comment (HTML) | After cleaning |
|---|---|
| @Yes. typically you need to reset the bounding box each time the frame is updated. Something like: <code>self.frame.bind(&quot;&lt;Configure&gt;&quot;, self.update_scroll_region)</code> for your bind and then in the function <code>update_scroll_region</code> you would do <code>self.canvas.configure( | @Yes. typically you need to reset the bounding box each time the frame is updated. Something like: self.frame.bind("<Configure>", self.update_scroll_region) for your bind and then in the function update_scroll_region you would do self.canvas.configure(scrollregion=self.canvas.bbox("all")). Take a lo |
| Welcome to SO. Please take the time to read <a href="https://stackoverflow.com/questions/how-to-ask">How to Ask</a> and <a href="https://stackoverflow.com/help/minimal-reproducible-example">minimal reproducible example</a>. It will help you craft solid questions that will hopefully get useful answer | Welcome to SO. Please take the time to read How to Ask and minimal reproducible example. It will help you craft solid questions that will hopefully get useful answers. Not sure if this SO answer helps: [link] Good luck! |
| @wjandrea nope it is described in most voted answer <a href="https://stackoverflow.com/a/23294659/9877065">stackoverflow.com/a/23294659/9877065</a> in the Encapsulating it All in a Function paragraph | @wjandrea nope it is described in most voted answer [link] in the Encapsulating it All in a Function paragraph |
| Check out <a href="https://stackoverflow.com/a/14994380">stackoverflow.com/a/14994380</a> and <a href="https://docs.python.org/3/library/datetime.html#datetime.date.strftime" rel="nofollow noreferrer">docs.python.org/3/library/datetime.html#datetime.date.strfti&zwnj;&#8203;me</a> | Check out [link] and docs.python.org/3/library/datetime.html#datetime.date.strftime |
| Someday someone will explain to me why people find the implementation details about when immutable objects are reused so fascinating.  (And many people seem to.)  Anyway, <a href="http://stackoverflow.com/a/15172182/487339">this answer</a> seems to get into some of the CPython guts, although I&#39;m | Someday someone will explain to me why people find the implementation details about when immutable objects are reused so fascinating. (And many people seem to.) Anyway, [link] seems to get into some of the CPython guts, although I'm far too lazy to verify the details myself. |
