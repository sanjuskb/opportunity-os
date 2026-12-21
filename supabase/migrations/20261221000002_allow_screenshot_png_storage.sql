-- Allow private Playwright receipt/evidence screenshot PNGs in the private `resumes` bucket.
-- Keeps the bucket private (public = false) and preserves existing document MIME types.

UPDATE storage.buckets
SET allowed_mime_types = (
  SELECT ARRAY(
    SELECT DISTINCT m
    FROM unnest(
      COALESCE(storage.buckets.allowed_mime_types, ARRAY[]::text[])
      || ARRAY['image/png']::text[]
    ) AS m
    ORDER BY m
  )
)
WHERE id = 'resumes';
