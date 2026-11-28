--
-- PostgreSQL database dump
--

-- Dumped from database version 16.4
-- Dumped by pg_dump version 16.4

SET statement_timeout = 0;
SET lock_timeout = 0;
SET idle_in_transaction_session_timeout = 0;
SET client_encoding = 'UTF8';
SET standard_conforming_strings = on;
SELECT pg_catalog.set_config('search_path', '', false);
SET check_function_bodies = false;
SET xmloption = content;
SET client_min_messages = warning;
SET row_security = off;

SET default_tablespace = '';

SET default_table_access_method = heap;

--
-- Name: career_occupations; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.career_occupations (
    id integer NOT NULL,
    career_id character varying(10) NOT NULL,
    occupation_id character varying(10) NOT NULL,
    mapping_method character varying(50) NOT NULL,
    confidence character varying(20) NOT NULL
);


--
-- Name: career_occupations_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.career_occupations_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: career_occupations_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.career_occupations_id_seq OWNED BY public.career_occupations.id;


--
-- Name: career_skills; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.career_skills (
    relationship_id character varying(10) NOT NULL,
    career_id character varying(10) NOT NULL,
    skill_id character varying(10) NOT NULL,
    evidence_source text NOT NULL,
    evidence_class character varying(30) NOT NULL,
    mapping_method text NOT NULL,
    confidence character varying(20) NOT NULL
);


--
-- Name: careers; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.careers (
    career_id character varying(10) NOT NULL,
    canonical_name text NOT NULL,
    domain text NOT NULL
);


--
-- Name: competency_skills; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.competency_skills (
    relationship_id character varying(10) NOT NULL,
    unit_id character varying(15) NOT NULL,
    skill_id character varying(10) NOT NULL,
    mapping_method text NOT NULL
);


--
-- Name: competency_units; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.competency_units (
    unit_id character varying(15) NOT NULL,
    standard_id character varying(10) NOT NULL,
    code text NOT NULL,
    title text NOT NULL
);


--
-- Name: etl_transform_log; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.etl_transform_log (
    log_id integer NOT NULL,
    table_name text NOT NULL,
    record_pk text NOT NULL,
    field_name text NOT NULL,
    raw_value text,
    transformed_value text,
    transform_type text NOT NULL,
    transformed_at timestamp with time zone DEFAULT now(),
    notes text
);


--
-- Name: etl_transform_log_log_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.etl_transform_log_log_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: etl_transform_log_log_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.etl_transform_log_log_id_seq OWNED BY public.etl_transform_log.log_id;


--
-- Name: occupation_competencies; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.occupation_competencies (
    id integer NOT NULL,
    occupation_id character varying(10) NOT NULL,
    standard_id character varying(10) NOT NULL,
    mapping_confidence character varying(20) NOT NULL
);


--
-- Name: occupation_competencies_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.occupation_competencies_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: occupation_competencies_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.occupation_competencies_id_seq OWNED BY public.occupation_competencies.id;


--
-- Name: occupation_source_mapping; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.occupation_source_mapping (
    mapping_id character varying(10) NOT NULL,
    occupation_id character varying(10) NOT NULL,
    source_name character varying(20) NOT NULL,
    source_code text NOT NULL,
    source_title text NOT NULL,
    mapping_method character varying(30) NOT NULL,
    confidence character varying(20) NOT NULL,
    source_scope text NOT NULL,
    provenance_id character varying(10),
    mapping_basis character varying(50) DEFAULT 'derived-manual-match'::character varying NOT NULL,
    CONSTRAINT occupation_source_mapping_mapping_basis_check CHECK (((mapping_basis)::text = ANY (ARRAY[('source-explicit'::character varying)::text, ('derived-manual-match'::character varying)::text, ('derived-deterministic'::character varying)::text, ('evidence-unavailable-ambiguous-source'::character varying)::text])))
);


--
-- Name: occupations; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.occupations (
    occupation_id character varying(10) NOT NULL,
    canonical_name text NOT NULL,
    classification text NOT NULL
);


--
-- Name: provenance; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.provenance (
    provenance_id character varying(10) NOT NULL,
    source_name text NOT NULL,
    document_id text NOT NULL,
    document_title text NOT NULL,
    version_or_year text NOT NULL,
    page_or_section text,
    url text,
    source_type text NOT NULL,
    scope_note text
);


--
-- Name: skill_groups; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.skill_groups (
    skill_group_id character varying(10) NOT NULL,
    name text NOT NULL
);


--
-- Name: skill_source_evidence; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.skill_source_evidence (
    evidence_id character varying(10) NOT NULL,
    skill_id character varying(10) NOT NULL,
    source_name character varying(20) NOT NULL,
    source_reference text NOT NULL,
    evidence_type text NOT NULL,
    confidence character varying(20) NOT NULL,
    note text,
    provenance_id character varying(10),
    mapping_basis character varying(50) DEFAULT 'derived-manual-match'::character varying NOT NULL,
    CONSTRAINT skill_source_evidence_mapping_basis_check CHECK (((mapping_basis)::text = ANY (ARRAY[('derived-deterministic'::character varying)::text, ('derived-manual-default'::character varying)::text, ('evidence-unavailable-ambiguous-source'::character varying)::text])))
);


--
-- Name: skills; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.skills (
    skill_id character varying(10) NOT NULL,
    canonical_name text NOT NULL,
    skill_group_id character varying(10) NOT NULL,
    status text NOT NULL
);


--
-- Name: skkni_standards; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.skkni_standards (
    standard_id character varying(10) NOT NULL,
    number integer NOT NULL,
    year integer NOT NULL,
    title text NOT NULL,
    field text NOT NULL,
    status text NOT NULL,
    unit_inventory_status character varying(30),
    unit_count_in_dataset integer,
    evidence_basis text,
    coverage_action_note text
);


--
-- Name: tasks; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.tasks (
    task_id character varying(10) NOT NULL,
    occupation_id character varying(10) NOT NULL,
    source_code text NOT NULL,
    task_description text NOT NULL,
    task_category text NOT NULL,
    importance numeric(5,2),
    source text NOT NULL,
    source_period integer,
    geography text
);


--
-- Name: technologies; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.technologies (
    technology_id character varying(10) NOT NULL,
    technology_name text NOT NULL,
    technology_type text NOT NULL,
    occupation_id character varying(10) NOT NULL,
    source text NOT NULL,
    source_period integer,
    geography text,
    frequency_pct numeric(5,2),
    evidence_note text
);


--
-- Name: user_certifications; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.user_certifications (
    certification_id integer NOT NULL,
    user_id integer NOT NULL,
    name text NOT NULL,
    issuer text,
    issue_date date,
    expiry_date date,
    credential_url text
);


--
-- Name: user_certifications_certification_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.user_certifications_certification_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: user_certifications_certification_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.user_certifications_certification_id_seq OWNED BY public.user_certifications.certification_id;


--
-- Name: user_education; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.user_education (
    education_id integer NOT NULL,
    user_id integer NOT NULL,
    institution text NOT NULL,
    degree text,
    field_of_study text,
    start_date date,
    end_date date,
    description text
);


--
-- Name: user_education_education_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.user_education_education_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: user_education_education_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.user_education_education_id_seq OWNED BY public.user_education.education_id;


--
-- Name: user_experience; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.user_experience (
    experience_id integer NOT NULL,
    user_id integer NOT NULL,
    company text NOT NULL,
    role_title text NOT NULL,
    employment_type character varying(30),
    start_date date,
    end_date date,
    description text
);


--
-- Name: user_experience_experience_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.user_experience_experience_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: user_experience_experience_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.user_experience_experience_id_seq OWNED BY public.user_experience.experience_id;


--
-- Name: user_preferences; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.user_preferences (
    user_id integer NOT NULL,
    preferred_domains text,
    weekly_learning_hours integer,
    preferred_learning_format text,
    career_goal_notes text
);


--
-- Name: user_profiles; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.user_profiles (
    user_id integer NOT NULL,
    headline text,
    summary text,
    target_domain text,
    updated_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: user_projects; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.user_projects (
    project_id integer NOT NULL,
    user_id integer NOT NULL,
    title text NOT NULL,
    description text,
    url text,
    role text
);


--
-- Name: user_projects_project_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.user_projects_project_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: user_projects_project_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.user_projects_project_id_seq OWNED BY public.user_projects.project_id;


--
-- Name: user_skill_evidence; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.user_skill_evidence (
    evidence_id integer NOT NULL,
    user_skill_id integer NOT NULL,
    evidence_type character varying(30) NOT NULL,
    source_table character varying(30),
    source_id integer,
    description text,
    url text,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: user_skill_evidence_evidence_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.user_skill_evidence_evidence_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: user_skill_evidence_evidence_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.user_skill_evidence_evidence_id_seq OWNED BY public.user_skill_evidence.evidence_id;


--
-- Name: user_skills; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.user_skills (
    user_skill_id integer NOT NULL,
    user_id integer NOT NULL,
    claimed_skill text NOT NULL,
    skill_id character varying(10),
    normalized_skill text,
    proficiency character varying(20),
    evidence_status character varying(20) DEFAULT 'none'::character varying NOT NULL,
    confidence character varying(20) DEFAULT 'unknown'::character varying NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: user_skills_user_skill_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.user_skills_user_skill_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: user_skills_user_skill_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.user_skills_user_skill_id_seq OWNED BY public.user_skills.user_skill_id;


--
-- Name: users; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.users (
    user_id integer NOT NULL,
    email text NOT NULL,
    full_name text NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: users_user_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.users_user_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: users_user_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.users_user_id_seq OWNED BY public.users.user_id;


--
-- Name: career_occupations id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.career_occupations ALTER COLUMN id SET DEFAULT nextval('public.career_occupations_id_seq'::regclass);


--
-- Name: etl_transform_log log_id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.etl_transform_log ALTER COLUMN log_id SET DEFAULT nextval('public.etl_transform_log_log_id_seq'::regclass);


--
-- Name: occupation_competencies id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.occupation_competencies ALTER COLUMN id SET DEFAULT nextval('public.occupation_competencies_id_seq'::regclass);


--
-- Name: user_certifications certification_id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.user_certifications ALTER COLUMN certification_id SET DEFAULT nextval('public.user_certifications_certification_id_seq'::regclass);


--
-- Name: user_education education_id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.user_education ALTER COLUMN education_id SET DEFAULT nextval('public.user_education_education_id_seq'::regclass);


--
-- Name: user_experience experience_id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.user_experience ALTER COLUMN experience_id SET DEFAULT nextval('public.user_experience_experience_id_seq'::regclass);


--
-- Name: user_projects project_id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.user_projects ALTER COLUMN project_id SET DEFAULT nextval('public.user_projects_project_id_seq'::regclass);


--
-- Name: user_skill_evidence evidence_id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.user_skill_evidence ALTER COLUMN evidence_id SET DEFAULT nextval('public.user_skill_evidence_evidence_id_seq'::regclass);


--
-- Name: user_skills user_skill_id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.user_skills ALTER COLUMN user_skill_id SET DEFAULT nextval('public.user_skills_user_skill_id_seq'::regclass);


--
-- Name: users user_id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.users ALTER COLUMN user_id SET DEFAULT nextval('public.users_user_id_seq'::regclass);


--
-- Name: career_occupations career_occupations_career_id_occupation_id_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.career_occupations
    ADD CONSTRAINT career_occupations_career_id_occupation_id_key UNIQUE (career_id, occupation_id);


--
-- Name: career_occupations career_occupations_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.career_occupations
    ADD CONSTRAINT career_occupations_pkey PRIMARY KEY (id);


--
-- Name: career_skills career_skills_career_id_skill_id_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.career_skills
    ADD CONSTRAINT career_skills_career_id_skill_id_key UNIQUE (career_id, skill_id);


--
-- Name: career_skills career_skills_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.career_skills
    ADD CONSTRAINT career_skills_pkey PRIMARY KEY (relationship_id);


--
-- Name: careers careers_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.careers
    ADD CONSTRAINT careers_pkey PRIMARY KEY (career_id);


--
-- Name: competency_skills competency_skills_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.competency_skills
    ADD CONSTRAINT competency_skills_pkey PRIMARY KEY (relationship_id);


--
-- Name: competency_skills competency_skills_unit_id_skill_id_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.competency_skills
    ADD CONSTRAINT competency_skills_unit_id_skill_id_key UNIQUE (unit_id, skill_id);


--
-- Name: competency_units competency_units_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.competency_units
    ADD CONSTRAINT competency_units_pkey PRIMARY KEY (unit_id);


--
-- Name: etl_transform_log etl_transform_log_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.etl_transform_log
    ADD CONSTRAINT etl_transform_log_pkey PRIMARY KEY (log_id);


--
-- Name: occupation_competencies occupation_competencies_occupation_id_standard_id_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.occupation_competencies
    ADD CONSTRAINT occupation_competencies_occupation_id_standard_id_key UNIQUE (occupation_id, standard_id);


--
-- Name: occupation_competencies occupation_competencies_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.occupation_competencies
    ADD CONSTRAINT occupation_competencies_pkey PRIMARY KEY (id);


--
-- Name: occupation_source_mapping occupation_source_mapping_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.occupation_source_mapping
    ADD CONSTRAINT occupation_source_mapping_pkey PRIMARY KEY (mapping_id);


--
-- Name: occupations occupations_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.occupations
    ADD CONSTRAINT occupations_pkey PRIMARY KEY (occupation_id);


--
-- Name: provenance provenance_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.provenance
    ADD CONSTRAINT provenance_pkey PRIMARY KEY (provenance_id);


--
-- Name: skill_groups skill_groups_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.skill_groups
    ADD CONSTRAINT skill_groups_pkey PRIMARY KEY (skill_group_id);


--
-- Name: skill_source_evidence skill_source_evidence_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.skill_source_evidence
    ADD CONSTRAINT skill_source_evidence_pkey PRIMARY KEY (evidence_id);


--
-- Name: skills skills_canonical_name_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.skills
    ADD CONSTRAINT skills_canonical_name_key UNIQUE (canonical_name);


--
-- Name: skills skills_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.skills
    ADD CONSTRAINT skills_pkey PRIMARY KEY (skill_id);


--
-- Name: skkni_standards skkni_standards_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.skkni_standards
    ADD CONSTRAINT skkni_standards_pkey PRIMARY KEY (standard_id);


--
-- Name: tasks tasks_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.tasks
    ADD CONSTRAINT tasks_pkey PRIMARY KEY (task_id);


--
-- Name: technologies technologies_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.technologies
    ADD CONSTRAINT technologies_pkey PRIMARY KEY (technology_id);


--
-- Name: user_certifications user_certifications_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.user_certifications
    ADD CONSTRAINT user_certifications_pkey PRIMARY KEY (certification_id);


--
-- Name: user_education user_education_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.user_education
    ADD CONSTRAINT user_education_pkey PRIMARY KEY (education_id);


--
-- Name: user_experience user_experience_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.user_experience
    ADD CONSTRAINT user_experience_pkey PRIMARY KEY (experience_id);


--
-- Name: user_preferences user_preferences_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.user_preferences
    ADD CONSTRAINT user_preferences_pkey PRIMARY KEY (user_id);


--
-- Name: user_profiles user_profiles_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.user_profiles
    ADD CONSTRAINT user_profiles_pkey PRIMARY KEY (user_id);


--
-- Name: user_projects user_projects_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.user_projects
    ADD CONSTRAINT user_projects_pkey PRIMARY KEY (project_id);


--
-- Name: user_skill_evidence user_skill_evidence_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.user_skill_evidence
    ADD CONSTRAINT user_skill_evidence_pkey PRIMARY KEY (evidence_id);


--
-- Name: user_skills user_skills_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.user_skills
    ADD CONSTRAINT user_skills_pkey PRIMARY KEY (user_skill_id);


--
-- Name: user_skills user_skills_user_id_claimed_skill_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.user_skills
    ADD CONSTRAINT user_skills_user_id_claimed_skill_key UNIQUE (user_id, claimed_skill);


--
-- Name: users users_email_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.users
    ADD CONSTRAINT users_email_key UNIQUE (email);


--
-- Name: users users_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.users
    ADD CONSTRAINT users_pkey PRIMARY KEY (user_id);


--
-- Name: idx_career_skills_career; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_career_skills_career ON public.career_skills USING btree (career_id);


--
-- Name: idx_career_skills_skill; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_career_skills_skill ON public.career_skills USING btree (skill_id);


--
-- Name: idx_competency_skills_skill; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_competency_skills_skill ON public.competency_skills USING btree (skill_id);


--
-- Name: idx_competency_skills_unit; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_competency_skills_unit ON public.competency_skills USING btree (unit_id);


--
-- Name: idx_competency_units_standard; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_competency_units_standard ON public.competency_units USING btree (standard_id);


--
-- Name: idx_osm_occupation; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_osm_occupation ON public.occupation_source_mapping USING btree (occupation_id);


--
-- Name: idx_sse_skill; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_sse_skill ON public.skill_source_evidence USING btree (skill_id);


--
-- Name: idx_tasks_occupation; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_tasks_occupation ON public.tasks USING btree (occupation_id);


--
-- Name: idx_technologies_occupation; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_technologies_occupation ON public.technologies USING btree (occupation_id);


--
-- Name: idx_user_certifications_user; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_user_certifications_user ON public.user_certifications USING btree (user_id);


--
-- Name: idx_user_education_user; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_user_education_user ON public.user_education USING btree (user_id);


--
-- Name: idx_user_experience_user; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_user_experience_user ON public.user_experience USING btree (user_id);


--
-- Name: idx_user_projects_user; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_user_projects_user ON public.user_projects USING btree (user_id);


--
-- Name: idx_user_skill_evidence_user_skill; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_user_skill_evidence_user_skill ON public.user_skill_evidence USING btree (user_skill_id);


--
-- Name: idx_user_skills_skill; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_user_skills_skill ON public.user_skills USING btree (skill_id);


--
-- Name: idx_user_skills_user; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_user_skills_user ON public.user_skills USING btree (user_id);


--
-- Name: career_occupations career_occupations_career_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.career_occupations
    ADD CONSTRAINT career_occupations_career_id_fkey FOREIGN KEY (career_id) REFERENCES public.careers(career_id);


--
-- Name: career_occupations career_occupations_occupation_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.career_occupations
    ADD CONSTRAINT career_occupations_occupation_id_fkey FOREIGN KEY (occupation_id) REFERENCES public.occupations(occupation_id);


--
-- Name: career_skills career_skills_career_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.career_skills
    ADD CONSTRAINT career_skills_career_id_fkey FOREIGN KEY (career_id) REFERENCES public.careers(career_id);


--
-- Name: career_skills career_skills_skill_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.career_skills
    ADD CONSTRAINT career_skills_skill_id_fkey FOREIGN KEY (skill_id) REFERENCES public.skills(skill_id);


--
-- Name: competency_skills competency_skills_skill_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.competency_skills
    ADD CONSTRAINT competency_skills_skill_id_fkey FOREIGN KEY (skill_id) REFERENCES public.skills(skill_id);


--
-- Name: competency_skills competency_skills_unit_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.competency_skills
    ADD CONSTRAINT competency_skills_unit_id_fkey FOREIGN KEY (unit_id) REFERENCES public.competency_units(unit_id);


--
-- Name: competency_units competency_units_standard_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.competency_units
    ADD CONSTRAINT competency_units_standard_id_fkey FOREIGN KEY (standard_id) REFERENCES public.skkni_standards(standard_id);


--
-- Name: occupation_competencies occupation_competencies_occupation_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.occupation_competencies
    ADD CONSTRAINT occupation_competencies_occupation_id_fkey FOREIGN KEY (occupation_id) REFERENCES public.occupations(occupation_id);


--
-- Name: occupation_competencies occupation_competencies_standard_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.occupation_competencies
    ADD CONSTRAINT occupation_competencies_standard_id_fkey FOREIGN KEY (standard_id) REFERENCES public.skkni_standards(standard_id);


--
-- Name: occupation_source_mapping occupation_source_mapping_occupation_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.occupation_source_mapping
    ADD CONSTRAINT occupation_source_mapping_occupation_id_fkey FOREIGN KEY (occupation_id) REFERENCES public.occupations(occupation_id);


--
-- Name: occupation_source_mapping occupation_source_mapping_provenance_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.occupation_source_mapping
    ADD CONSTRAINT occupation_source_mapping_provenance_id_fkey FOREIGN KEY (provenance_id) REFERENCES public.provenance(provenance_id);


--
-- Name: skill_source_evidence skill_source_evidence_provenance_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.skill_source_evidence
    ADD CONSTRAINT skill_source_evidence_provenance_id_fkey FOREIGN KEY (provenance_id) REFERENCES public.provenance(provenance_id);


--
-- Name: skill_source_evidence skill_source_evidence_skill_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.skill_source_evidence
    ADD CONSTRAINT skill_source_evidence_skill_id_fkey FOREIGN KEY (skill_id) REFERENCES public.skills(skill_id);


--
-- Name: skills skills_skill_group_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.skills
    ADD CONSTRAINT skills_skill_group_id_fkey FOREIGN KEY (skill_group_id) REFERENCES public.skill_groups(skill_group_id);


--
-- Name: tasks tasks_occupation_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.tasks
    ADD CONSTRAINT tasks_occupation_id_fkey FOREIGN KEY (occupation_id) REFERENCES public.occupations(occupation_id);


--
-- Name: technologies technologies_occupation_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.technologies
    ADD CONSTRAINT technologies_occupation_id_fkey FOREIGN KEY (occupation_id) REFERENCES public.occupations(occupation_id);


--
-- Name: user_certifications user_certifications_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.user_certifications
    ADD CONSTRAINT user_certifications_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(user_id) ON DELETE CASCADE;


--
-- Name: user_education user_education_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.user_education
    ADD CONSTRAINT user_education_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(user_id) ON DELETE CASCADE;


--
-- Name: user_experience user_experience_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.user_experience
    ADD CONSTRAINT user_experience_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(user_id) ON DELETE CASCADE;


--
-- Name: user_preferences user_preferences_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.user_preferences
    ADD CONSTRAINT user_preferences_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(user_id) ON DELETE CASCADE;


--
-- Name: user_profiles user_profiles_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.user_profiles
    ADD CONSTRAINT user_profiles_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(user_id) ON DELETE CASCADE;


--
-- Name: user_projects user_projects_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.user_projects
    ADD CONSTRAINT user_projects_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(user_id) ON DELETE CASCADE;


--
-- Name: user_skill_evidence user_skill_evidence_user_skill_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.user_skill_evidence
    ADD CONSTRAINT user_skill_evidence_user_skill_id_fkey FOREIGN KEY (user_skill_id) REFERENCES public.user_skills(user_skill_id) ON DELETE CASCADE;


--
-- Name: user_skills user_skills_skill_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.user_skills
    ADD CONSTRAINT user_skills_skill_id_fkey FOREIGN KEY (skill_id) REFERENCES public.skills(skill_id);


--
-- Name: user_skills user_skills_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.user_skills
    ADD CONSTRAINT user_skills_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(user_id) ON DELETE CASCADE;


--
-- PostgreSQL database dump complete
--

