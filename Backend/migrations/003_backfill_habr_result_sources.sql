-- Historic result entries and attempt answers are both ordered by question UUID.
-- Match the saved answer label as an additional guard before attaching provenance.
WITH habr_attempts AS (
    SELECT r.attempt_id, r.answers, p.payload
    FROM assessment_results r
    JOIN assessment_attempts a ON a.id = r.attempt_id
    JOIN draft_publications p ON p.quiz_id = a.quiz_id OR p.poll_id = a.poll_id
    WHERE p.payload ->> 'source_url' LIKE 'https://habr.com/%'
),
numbered AS (
    SELECT aa.attempt_id, coalesce(aa.question_id, aa.poll_question_id) AS question_id,
           aa.value, row_number() OVER (
               PARTITION BY aa.attempt_id ORDER BY coalesce(aa.question_id, aa.poll_question_id)
           ) AS position,
           count(*) OVER (PARTITION BY aa.attempt_id) AS answer_count
    FROM attempt_answers aa
    JOIN habr_attempts h ON h.attempt_id = aa.attempt_id
),
updated_answers AS (
    SELECT h.attempt_id, e.position,
           CASE WHEN q.question IS NOT NULL AND matches.label = e.answer ->> 'answer'
                     AND coalesce(e.answer -> 'sources', '[]'::jsonb) = '[]'::jsonb
                THEN jsonb_set(e.answer, '{sources}', coalesce(
                    refs.sources,
                    jsonb_build_array(jsonb_strip_nulls(jsonb_build_object(
                        'url', coalesce(q.question #>> '{topic_source,url}', h.payload ->> 'source_url'),
                        'title', q.question #>> '{topic_source,title}'
                    )))
                ))
                ELSE e.answer
           END AS answer
    FROM habr_attempts h
    CROSS JOIN LATERAL jsonb_array_elements(h.answers) WITH ORDINALITY AS e(answer, position)
    LEFT JOIN numbered n ON n.attempt_id = h.attempt_id AND n.position = e.position
                         AND n.answer_count = jsonb_array_length(h.answers)
    LEFT JOIN LATERAL (
        SELECT item AS question
        FROM jsonb_array_elements(h.payload -> 'questions') item
        WHERE item ->> 'question_id' = n.question_id::text
    ) q ON true
    LEFT JOIN LATERAL (
        SELECT coalesce((
            SELECT option ->> 'text' FROM jsonb_array_elements(q.question -> 'options') option
            WHERE option ->> 'id' = n.value
        ), n.value) AS label
    ) matches ON true
    LEFT JOIN LATERAL (
        SELECT jsonb_agg(jsonb_build_object('url', ref ->> 'source_url', 'quote', ref ->> 'quote')
                         ORDER BY ord) AS sources
        FROM jsonb_array_elements(q.question -> 'evidence') WITH ORDINALITY AS v(ref, ord)
        WHERE ref ->> 'source_url' IS NOT NULL
    ) refs ON true
),
snapshots AS (
    SELECT attempt_id, jsonb_agg(answer ORDER BY position) AS answers
    FROM updated_answers
    GROUP BY attempt_id
)
UPDATE assessment_results r
SET answers = s.answers
FROM snapshots s
WHERE r.attempt_id = s.attempt_id AND r.answers IS DISTINCT FROM s.answers
RETURNING r.attempt_id, r.kind;
