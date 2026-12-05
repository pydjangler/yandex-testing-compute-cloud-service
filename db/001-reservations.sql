CREATE TABLE reservations (
    reservation_id uuid PRIMARY KEY,
    resource_id text NOT NULL UNIQUE,
    user_id text NOT NULL,
    instance_type text NOT NULL,
    zone text NOT NULL,
    os_image_id text NOT NULL,
    duration_hours numeric NOT NULL CHECK (duration_hours > 0 AND duration_hours = trunc(duration_hours)),
    total_cost numeric NOT NULL CHECK (total_cost >= 0),
    billing_starts_in bigint NOT NULL CHECK (billing_starts_in >= 0)
);
