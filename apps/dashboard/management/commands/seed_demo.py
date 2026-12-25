from datetime import date, timedelta
from decimal import Decimal
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone
from apps.accounts.models import StudentProfile, User
from apps.agent.models import StudyPlan
from apps.dashboard.models import AcademicRecord, Subject, Topic
from apps.quizzes.models import AttemptAnswer, Option, Question, Quiz, QuizAttempt


class Command(BaseCommand):
    help = 'Seed clearly labelled SYNTHETIC demo teachers, students, subjects, records, quizzes, attempts, and study plans.'

    @transaction.atomic
    def handle(self, *args, **options):
        self.stdout.write(self.style.WARNING('=== Seeding EduMind AI [SYNTHETIC DEMO DATA] ==='))

        # 1. Synthetic Teachers
        teacher_specs = [
            {
                'email': 'elena.vance@edumind.demo',
                'first_name': 'Elena',
                'last_name': 'Vance',
                'track': 'AP STEM Lead · 4 Classes (Synthetic)',
            },
            {
                'email': 'marcus.reed@edumind.demo',
                'first_name': 'Marcus',
                'last_name': 'Reed',
                'track': 'Chemistry & CS Dept (Synthetic)',
            },
        ]
        teachers = []
        for spec in teacher_specs:
            t, created = User.objects.get_or_create(
                email=spec['email'],
                defaults={
                    'username': spec['email'],
                    'first_name': spec['first_name'],
                    'last_name': spec['last_name'],
                    'role': User.Role.TEACHER,
                    'academic_track': spec['track'],
                },
            )
            if created:
                t.set_password('DemoTeacher123!')
                t.save()
            teachers.append(t)

        lead_teacher, second_teacher = teachers[0], teachers[1]

        # 2. Subjects & Topics
        subjects_spec = [
            {
                'code': 'CALC-BC',
                'name': 'AP Calculus BC',
                'description': 'Integration techniques, differential equations, and infinite series.',
                'teacher': lead_teacher,
                'topics': ['Integration by Parts', 'Taylor Remainder & Error', 'Ratio Test & Series'],
            },
            {
                'code': 'PHYS-C',
                'name': 'AP Physics C',
                'description': 'Classical mechanics, rotational dynamics, and electromagnetism.',
                'teacher': lead_teacher,
                'topics': ["Gauss's Law & Flux", 'Rotational Torque', 'Simple Harmonic Motion'],
            },
            {
                'code': 'CHEM-ORG',
                'name': 'Organic Chemistry',
                'description': 'Stereochemistry, CIP priority rules, and reaction mechanisms.',
                'teacher': second_teacher,
                'topics': ['Stereoisomers & CIP', 'SN1 / SN2 Mechanisms', 'Acid-Base Equilibria'],
            },
            {
                'code': 'CS-AP',
                'name': 'AP Computer Science',
                'description': 'Algorithms, recursion, data structures, and runtime analysis.',
                'teacher': second_teacher,
                'topics': ['Recursion & Trees', 'Graph Traversal', 'Algorithm Complexity'],
            },
        ]

        subject_map = {}
        topic_map = {}
        for s_spec in subjects_spec:
            subj, _ = Subject.objects.update_or_create(
                code=s_spec['code'],
                defaults={
                    'name': s_spec['name'],
                    'description': s_spec['description'],
                    'teacher': s_spec['teacher'],
                    'is_synthetic': True,
                },
            )
            subject_map[s_spec['code']] = subj
            for idx, t_name in enumerate(s_spec['topics'], start=1):
                topic, _ = Topic.objects.get_or_create(
                    subject=subj,
                    name=t_name,
                    defaults={'order': idx},
                )
                topic_map[t_name] = topic

        # 3. Synthetic Students & Profiles
        students_spec = [
            {
                'email': 'maya.lin@edumind.demo',
                'first_name': 'Maya',
                'last_name': 'Lin',
                'code': 'STU-2001',
                'section': 'Calc BC · Sec 1',
                'advisor': lead_teacher,
                'base_exam': 88,
                'base_assign': 91,
                'base_att': 97,
                'base_hours': 4.8,
                'trend': 1.2,
            },
            {
                'email': 'jordan.rivera@edumind.demo',
                'first_name': 'Jordan',
                'last_name': 'Rivera',
                'code': 'STU-2049',
                'section': 'Calc BC · Sec 2',
                'advisor': lead_teacher,
                'base_exam': 72,
                'base_assign': 70,
                'base_att': 79,
                'base_hours': 2.1,
                'trend': -1.6,
            },
            {
                'email': 'kiran.patel@edumind.demo',
                'first_name': 'Kiran',
                'last_name': 'Patel',
                'code': 'STU-2118',
                'section': 'Physics C · Sec 1',
                'advisor': lead_teacher,
                'base_exam': 68,
                'base_assign': 71,
                'base_att': 83,
                'base_hours': 2.4,
                'trend': -0.8,
            },
            {
                'email': 'sofia.chen@edumind.demo',
                'first_name': 'Sofia',
                'last_name': 'Chen',
                'code': 'STU-2084',
                'section': 'Calc BC · Sec 1',
                'advisor': lead_teacher,
                'base_exam': 76,
                'base_assign': 80,
                'base_att': 91,
                'base_hours': 3.5,
                'trend': 0.5,
            },
            {
                'email': 'marcus.brooks@edumind.demo',
                'first_name': 'Marcus',
                'last_name': 'Brooks',
                'code': 'STU-2152',
                'section': 'Physics C · Sec 2',
                'advisor': lead_teacher,
                'base_exam': 75,
                'base_assign': 78,
                'base_att': 89,
                'base_hours': 3.1,
                'trend': 0.4,
            },
            {
                'email': 'aiden.lin@edumind.demo',
                'first_name': 'Aiden',
                'last_name': 'Lin',
                'code': 'STU-2190',
                'section': 'Organic Chem · Sec 1',
                'advisor': second_teacher,
                'base_exam': 84,
                'base_assign': 86,
                'base_att': 94,
                'base_hours': 4.1,
                'trend': 0.9,
            },
        ]

        profiles = {}
        for sp in students_spec:
            u, created = User.objects.get_or_create(
                email=sp['email'],
                defaults={
                    'username': sp['email'],
                    'first_name': sp['first_name'],
                    'last_name': sp['last_name'],
                    'role': User.Role.STUDENT,
                    'academic_track': f"Grade 11 · {sp['section']} (Synthetic)",
                    'study_goal': 'Synthetic demo target: achieve 85%+ mastery across STEM courses.',
                },
            )
            if created:
                u.set_password('DemoStudent123!')
                u.save()
            prof, _ = StudentProfile.objects.update_or_create(
                user=u,
                defaults={
                    'student_code': sp['code'],
                    'grade_level': 'Grade 11',
                    'section': sp['section'],
                    'advisor': sp['advisor'],
                    'is_synthetic': True,
                },
            )
            profiles[sp['email']] = (prof, sp)

        # 4. Synthetic Multi-Week Academic Records (6 weeks x 4 subjects per student)
        start_day = date.today() - timedelta(weeks=5)
        subj_offsets = {'CALC-BC': 0, 'PHYS-C': 2, 'CHEM-ORG': -6, 'CS-AP': 4}

        for email, (prof, sp) in profiles.items():
            for wk in range(6):
                rec_date = start_day + timedelta(weeks=wk)
                wk_label = f'Wk {wk + 1}'
                for code, subj in subject_map.items():
                    offset = subj_offsets[code]
                    exam = max(45, min(99, round(sp['base_exam'] + wk * sp['trend'] + offset, 1)))
                    assign = max(50, min(100, round(sp['base_assign'] + wk * sp['trend'] + offset * 0.7, 1)))
                    att = max(65, min(100, round(sp['base_att'] + (wk % 2 - 0.5) * 2, 1)))
                    hrs = max(1.0, round(sp['base_hours'] + (wk * 0.15 if sp['trend'] > 0 else -wk * 0.05) + (0.3 if code == 'CALC-BC' else 0), 2))
                    AcademicRecord.objects.update_or_create(
                        student=prof,
                        subject=subj,
                        week_label=wk_label,
                        defaults={
                            'recorded_date': rec_date,
                            'study_hours': Decimal(str(hrs)),
                            'attendance_rate': Decimal(str(att)),
                            'assignment_score': Decimal(str(assign)),
                            'exam_score': Decimal(str(exam)),
                            'is_synthetic': True,
                        },
                    )

        # 5. Synthetic Quizzes, Questions & Options
        quizzes_spec = [
            {
                'title': 'Integration by Parts & Series',
                'subject': subject_map['CALC-BC'],
                'teacher': lead_teacher,
                'time_limit': 25,
                'description': '[Synthetic] Remediation set covering tabular integration, Taylor bounds, and ratio test convergence.',
                'questions': [
                    {
                        'topic': topic_map['Integration by Parts'],
                        'difficulty': 'medium',
                        'points': 4,
                        'prompt': 'Evaluate the indefinite integral ∫ x² · eˣ dx using integration by parts.',
                        'explanation': 'Applying tabular integration twice yields eˣ(x² - 2x + 2) + C.',
                        'options': [
                            ('x² eˣ - 2x eˣ - 2eˣ + C', False),
                            ('x² eˣ - 2x eˣ + 2eˣ + C', True),
                            ('x² eˣ + 2x eˣ + 2eˣ + C', False),
                            ('(x² - 2x) eˣ + C', False),
                        ],
                    },
                    {
                        'topic': topic_map['Integration by Parts'],
                        'difficulty': 'easy',
                        'points': 3,
                        'prompt': 'Using the LIATE heuristic for ∫ x · ln(x) dx, which term should be chosen as u?',
                        'explanation': 'Logarithmic functions (L) precede Algebraic functions (A) in LIATE.',
                        'options': [
                            ('u = x', False),
                            ('u = ln(x)', True),
                            ('u = x · ln(x)', False),
                            ('u = 1/x', False),
                        ],
                    },
                    {
                        'topic': topic_map['Taylor Remainder & Error'],
                        'difficulty': 'hard',
                        'points': 5,
                        'prompt': 'In the Lagrange Error Bound |Rₙ(x)| ≤ M |x - c|ⁿ⁺¹ / (n+1)!, what does M represent?',
                        'explanation': 'M is the maximum value of |f^(n+1)(z)| on the interval between c and x.',
                        'options': [
                            ('The value of fⁿ(c)', False),
                            ('The maximum of |f^(n+1)(z)| between c and x', True),
                            ('The partial sum Sₙ(x)', False),
                            ('The radius of convergence R', False),
                        ],
                    },
                    {
                        'topic': topic_map['Ratio Test & Series'],
                        'difficulty': 'medium',
                        'points': 4,
                        'prompt': 'If the Ratio Test produces L = lim |aₙ₊₁ / aₙ| = 1, what is the correct conclusion?',
                        'explanation': 'When L = 1, the Ratio Test is inconclusive and another convergence test is required.',
                        'options': [
                            ('The series always converges', False),
                            ('The series always diverges', False),
                            ('The Ratio Test is inconclusive', True),
                            ('The series converges conditionally', False),
                        ],
                    },
                ],
            },
            {
                'title': "Gauss's Law & Rotational Torque",
                'subject': subject_map['PHYS-C'],
                'teacher': lead_teacher,
                'time_limit': 20,
                'description': '[Synthetic] Symmetry-based electric flux and rigid-body rotational torque checks.',
                'questions': [
                    {
                        'topic': topic_map["Gauss's Law & Flux"],
                        'difficulty': 'medium',
                        'points': 4,
                        'prompt': 'According to Gauss’s Law, total electric flux Φ_E through a closed surface depends on:',
                        'explanation': 'Φ_E = Q_enclosed / ε₀ depends solely on the net enclosed charge.',
                        'options': [
                            ('The radius of the Gaussian sphere', False),
                            ('Only the net charge enclosed inside the surface', True),
                            ('Charges outside the surface', False),
                            ('The surface area alone', False),
                        ],
                    },
                    {
                        'topic': topic_map['Rotational Torque'],
                        'difficulty': 'medium',
                        'points': 4,
                        'prompt': 'A force F is applied perpendicular to a wrench of length r. What is the magnitude of torque τ?',
                        'explanation': 'τ = r · F · sin(90°) = rF.',
                        'options': [
                            ('r / F', False),
                            ('r · F', True),
                            ('F / r²', False),
                            ('0', False),
                        ],
                    },
                    {
                        'topic': topic_map['Simple Harmonic Motion'],
                        'difficulty': 'easy',
                        'points': 3,
                        'prompt': 'Where is the speed of a mass on a horizontal spring greatest during SHM?',
                        'explanation': 'Potential energy is zero and kinetic energy peaks at equilibrium x = 0.',
                        'options': [
                            ('At maximum positive amplitude +A', False),
                            ('At maximum negative amplitude -A', False),
                            ('At the equilibrium position x = 0', True),
                            ('Halfway to the amplitude', False),
                        ],
                    },
                ],
            },
            {
                'title': 'Stereochemistry & CIP Priority Rules',
                'subject': subject_map['CHEM-ORG'],
                'teacher': second_teacher,
                'time_limit': 15,
                'description': '[Synthetic] Chiral centers, R/S configuration, and SN1/SN2 reactivity drills.',
                'questions': [
                    {
                        'topic': topic_map['Stereoisomers & CIP'],
                        'difficulty': 'easy',
                        'points': 3,
                        'prompt': 'Under Cahn-Ingold-Prelog (CIP) rules, how is Priority 1 assigned among directly bonded atoms?',
                        'explanation': 'The directly attached atom with the highest atomic number receives Priority 1.',
                        'options': [
                            ('Lowest molecular mass', False),
                            ('Highest atomic number of the directly attached atom', True),
                            ('Alphabetical order of functional groups', False),
                            ('Highest electronegativity only', False),
                        ],
                    },
                    {
                        'topic': topic_map['Stereoisomers & CIP'],
                        'difficulty': 'medium',
                        'points': 4,
                        'prompt': 'With Priority 4 pointing away (dashed), priorities 1 → 2 → 3 going clockwise indicate:',
                        'explanation': 'Clockwise order with Priority 4 in the back corresponds to R configuration.',
                        'options': [
                            ('R configuration', True),
                            ('S configuration', False),
                            ('Meso compound', False),
                            ('Achiral center', False),
                        ],
                    },
                    {
                        'topic': topic_map['SN1 / SN2 Mechanisms'],
                        'difficulty': 'medium',
                        'points': 4,
                        'prompt': 'What stereochemical outcome characterizes an SN2 nucleophilic substitution at a chiral center?',
                        'explanation': 'Backside attack in SN2 causes Walden inversion of configuration.',
                        'options': [
                            ('Complete retention of configuration', False),
                            ('Inversion of configuration', True),
                            ('50:50 racemization', False),
                            ('Elimination only', False),
                        ],
                    },
                ],
            },
            {
                'title': 'Algorithms, Recursion & Complexity',
                'subject': subject_map['CS-AP'],
                'teacher': second_teacher,
                'time_limit': 15,
                'description': '[Synthetic] Big-O time complexity and tree/graph traversal checkpoints.',
                'questions': [
                    {
                        'topic': topic_map['Algorithm Complexity'],
                        'difficulty': 'easy',
                        'points': 3,
                        'prompt': 'What is the worst-case time complexity of binary search on a sorted array of n items?',
                        'explanation': 'Binary search halves the search space each step: O(log n).',
                        'options': [
                            ('O(1)', False),
                            ('O(log n)', True),
                            ('O(n)', False),
                            ('O(n log n)', False),
                        ],
                    },
                    {
                        'topic': topic_map['Graph Traversal'],
                        'difficulty': 'medium',
                        'points': 4,
                        'prompt': 'Which data structure is classically used to implement Breadth-First Search (BFS)?',
                        'explanation': 'BFS explores nodes level by level using a FIFO Queue.',
                        'options': [
                            ('Stack', False),
                            ('Queue', True),
                            ('Binary Heap', False),
                            ('Disjoint Set', False),
                        ],
                    },
                    {
                        'topic': topic_map['Recursion & Trees'],
                        'difficulty': 'medium',
                        'points': 4,
                        'prompt': 'Which Binary Search Tree traversal visits nodes in non-decreasing sorted order?',
                        'explanation': 'In-order traversal visits Left -> Root -> Right.',
                        'options': [
                            ('Pre-order', False),
                            ('In-order', True),
                            ('Post-order', False),
                            ('Level-order', False),
                        ],
                    },
                ],
            },
        ]

        created_quizzes = []
        for qz_spec in quizzes_spec:
            quiz, _ = Quiz.objects.update_or_create(
                title=qz_spec['title'],
                subject=qz_spec['subject'],
                defaults={
                    'description': qz_spec['description'],
                    'created_by': qz_spec['teacher'],
                    'time_limit_minutes': qz_spec['time_limit'],
                    'is_published': True,
                    'is_synthetic': True,
                },
            )
            if not quiz.questions.exists():
                for idx, q_spec in enumerate(qz_spec['questions'], start=1):
                    question = Question.objects.create(
                        quiz=quiz,
                        topic=q_spec['topic'],
                        prompt=q_spec['prompt'],
                        difficulty=q_spec['difficulty'],
                        points=q_spec['points'],
                        explanation=q_spec['explanation'],
                        order=idx,
                    )
                    for o_idx, (opt_text, is_corr) in enumerate(q_spec['options'], start=1):
                        Option.objects.create(
                            question=question,
                            text=opt_text,
                            is_correct=is_corr,
                            order=o_idx,
                        )
            created_quizzes.append(quiz)

        # 6. Synthetic Completed Quiz Attempts so results, weak topics, and dashboards work right away
        maya_user = profiles['maya.lin@edumind.demo'][0].user
        jordan_user = profiles['jordan.rivera@edumind.demo'][0].user
        kiran_user = profiles['kiran.patel@edumind.demo'][0].user

        def seed_attempt(student_user, quiz, miss_indices):
            if QuizAttempt.objects.filter(student=student_user, quiz=quiz, is_synthetic=True).exists():
                return
            now = timezone.now() - timedelta(days=2)
            attempt = QuizAttempt.objects.create(
                quiz=quiz,
                student=student_user,
                expires_at=now + timedelta(minutes=quiz.time_limit_minutes),
                submitted_at=now + timedelta(minutes=12),
                is_completed=True,
                is_synthetic=True,
            )
            QuizAttempt.objects.filter(pk=attempt.pk).update(started_at=now)
            earned = Decimal('0')
            total = Decimal('0')
            for idx, q in enumerate(quiz.questions.all()):
                total += Decimal(str(q.points))
                opts = list(q.options.all())
                if idx in miss_indices:
                    chosen = next((o for o in opts if not o.is_correct), opts[0])
                else:
                    chosen = next((o for o in opts if o.is_correct), opts[0])
                ok = bool(chosen and chosen.is_correct)
                pts = Decimal(str(q.points)) if ok else Decimal('0')
                earned += pts
                AttemptAnswer.objects.create(
                    attempt=attempt,
                    question=q,
                    selected_option=chosen,
                    is_correct=ok,
                    points_earned=pts,
                )
            pct = round((earned / total) * Decimal('100'), 2) if total > 0 else Decimal('0')
            attempt.score = earned
            attempt.max_score = total
            attempt.percentage = pct
            attempt.save(update_fields=['score', 'max_score', 'percentage'])

        # Maya misses Q3 (Taylor Error) on Calc BC, aces Physics & CS, misses Q3 on Chem
        seed_attempt(maya_user, created_quizzes[0], miss_indices={2})
        seed_attempt(maya_user, created_quizzes[1], miss_indices=set())
        seed_attempt(maya_user, created_quizzes[2], miss_indices={2})
        # Jordan misses Taylor Error & Ratio Test on Calc BC and Gauss's Law on Physics
        seed_attempt(jordan_user, created_quizzes[0], miss_indices={2, 3})
        seed_attempt(jordan_user, created_quizzes[1], miss_indices={0, 1})
        # Kiran misses Physics questions
        seed_attempt(kiran_user, created_quizzes[1], miss_indices={0, 1})

        # 7. Synthetic Study Plans
        study_specs = [
            (
                profiles['maya.lin@edumind.demo'][0],
                subject_map['CHEM-ORG'],
                topic_map['SN1 / SN2 Mechanisms'],
                '[Synthetic] Review SN1 vs SN2 stereochemical outcomes',
                'Focus on backside attack inversion and solvent effects.',
                25,
                'Week 3',
                StudyPlan.Status.IN_PROGRESS,
            ),
            (
                profiles['maya.lin@edumind.demo'][0],
                subject_map['CALC-BC'],
                topic_map['Taylor Remainder & Error'],
                '[Synthetic] Complete 5 Lagrange Error Bound proofs',
                'Practice identifying upper bound M on [c, x].',
                20,
                'Week 3',
                StudyPlan.Status.PENDING,
            ),
            (
                profiles['maya.lin@edumind.demo'][0],
                subject_map['PHYS-C'],
                topic_map['Rotational Torque'],
                '[Synthetic] Rotational torque free-body review',
                'Solved 10 perpendicular lever-arm problems.',
                15,
                'Week 2',
                StudyPlan.Status.COMPLETED,
            ),
            (
                profiles['jordan.rivera@edumind.demo'][0],
                subject_map['CALC-BC'],
                topic_map['Taylor Remainder & Error'],
                '[Synthetic] 3-Day Taylor Remainder Recovery Sprint',
                'Step-by-step practice on bounding |f^(n+1)(z)|.',
                35,
                'Week 3',
                StudyPlan.Status.IN_PROGRESS,
            ),
        ]
        for prof, subj, topic, title, desc, mins, phase, status in study_specs:
            StudyPlan.objects.get_or_create(
                student=prof,
                title=title,
                defaults={
                    'subject': subj,
                    'topic': topic,
                    'description': desc,
                    'recommended_minutes': mins,
                    'phase_label': phase,
                    'status': status,
                    'is_synthetic': True,
                },
            )

        from apps.agent.tools import ensure_study_resources_seeded
        ensure_study_resources_seeded()

        self.stdout.write(self.style.SUCCESS('Synthetic demo data seeded successfully!'))
        self.stdout.write('  Demo Teacher: elena.vance@edumind.demo / DemoTeacher123!')
        self.stdout.write('  Demo Student: maya.lin@edumind.demo / DemoStudent123!')
        self.stdout.write('  Demo Student (struggling): jordan.rivera@edumind.demo / DemoStudent123!')
