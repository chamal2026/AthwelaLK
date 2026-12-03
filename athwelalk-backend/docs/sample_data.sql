-- OPTIONAL sample rows so you can try the API on an empty database.
-- Everything here is made up for testing (names end with "(test data)"). It is NOT government data.
-- Safe to run more than once. Run it in pgAdmin (Query Tool) or:
--     psql -h 127.0.0.1 -U athwelalk_dev -d athwelalkdb -f docs/sample_data.sql
-- To remove it again, run the DELETE lines at the bottom.

INSERT INTO departments (department_id, department_name, department_name_si, website, phone) VALUES
  (9001, 'Sample Department (test data)', 'නියැදි දෙපාර්තමේන්තුව (පරීක්ෂණ දත්ත)', 'https://example.gov.lk', '0110000000')
ON CONFLICT DO NOTHING;

INSERT INTO services (service_id, department_id, service_name, service_name_si, description, processing_days, official_source_url, last_verified_date) VALUES
  (9001, 9001, 'Sample Passport Service (test data)', 'නියැදි සේවාව (පරීක්ෂණ දත්ත)', 'Made-up service used to test the API.', 14, 'https://example.gov.lk/passport', DATE '2026-12-01'),
  (9002, 9001, 'Sample Licence Service (test data)', NULL, 'Made-up service used to test the API.', 7, NULL, NULL)
ON CONFLICT DO NOTHING;

INSERT INTO requirements (requirement_id, title, description, how_to_obtain) VALUES
  (9001, 'Sample birth certificate (test data)', 'Original certificate', 'Sample office'),
  (9002, 'Sample photograph (test data)', 'Two recent photos', NULL),
  (9003, 'Sample ID card (test data)', NULL, NULL)
ON CONFLICT DO NOTHING;

INSERT INTO service_requirements (service_requirement_id, service_id, requirement_id, scenario, is_mandatory) VALUES
  (9001, 9001, 9001, 'first_time', TRUE),
  (9002, 9001, 9002, 'first_time', TRUE),
  (9003, 9001, 9003, 'first_time', FALSE),
  (9004, 9001, 9001, 'renewal', TRUE)
ON CONFLICT DO NOTHING;

INSERT INTO forms (form_id, service_id, form_name, form_url) VALUES
  (9001, 9001, 'Sample application form (test data)', 'https://example.gov.lk/form.pdf')
ON CONFLICT DO NOTHING;

INSERT INTO offices (office_id, department_id, office_name, address, district, latitude, longitude, opening_hours, phone) VALUES
  (9001, 9001, 'Sample Head Office (test data)', '1 Sample Road, Colombo', 'Colombo', 6.9271, 79.8612, 'Mon-Fri 8.30-16.30', '0110000001'),
  (9002, 9001, 'Sample Regional Office (test data)', '2 Sample Road, Kandy', 'Kandy', NULL, NULL, 'Mon-Fri 8.30-16.30', NULL)
ON CONFLICT DO NOTHING;

INSERT INTO office_services (office_id, service_id) VALUES (9001, 9001), (9001, 9002), (9002, 9001)
ON CONFLICT DO NOTHING;

-- To remove the sample rows:
-- DELETE FROM departments WHERE department_id = 9001;     -- also removes the rest through the cascade
-- DELETE FROM requirements WHERE requirement_id IN (9001, 9002, 9003);
