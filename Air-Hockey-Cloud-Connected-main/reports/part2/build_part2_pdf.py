from __future__ import annotations

from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    Image as RLImage,
    KeepTogether,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from build_part2_report import (
    DATASETS,
    DOCX_PATH,
    ROOT,
    build_resource_rows,
    build_summary_tables,
    first_failure,
    fmt_num,
    fmt_ratio,
    fmt_seconds,
    load_data,
    make_images,
    max_ok_under,
    row_at,
)


OUT = ROOT / "reports" / "part2"
PDF_PATH = OUT / "CloudMorph_Project_Part2_Report.pdf"


BLUE = colors.HexColor("#2E74B5")
DARK_BLUE = colors.HexColor("#0B2545")
MID_BLUE = colors.HexColor("#1F4D78")
MUTED = colors.HexColor("#5C6670")
LIGHT = colors.HexColor("#F4F7FB")
HEADER = colors.HexColor("#E8EEF5")
BORDER = colors.HexColor("#CAD3DF")
ACCENT_GREEN = colors.HexColor("#59A14F")
ACCENT_ORANGE = colors.HexColor("#F28E2B")
ACCENT_RED = colors.HexColor("#E15759")


def styles():
    base = getSampleStyleSheet()
    base.add(
        ParagraphStyle(
            name="CoverKicker",
            fontName="Helvetica-Bold",
            fontSize=13,
            leading=16,
            textColor=BLUE,
            spaceAfter=28,
        )
    )
    base.add(
        ParagraphStyle(
            name="CoverTitle",
            fontName="Helvetica-Bold",
            fontSize=30,
            leading=36,
            textColor=DARK_BLUE,
            spaceAfter=8,
        )
    )
    base.add(
        ParagraphStyle(
            name="CoverSubtitle",
            fontName="Helvetica",
            fontSize=14,
            leading=19,
            textColor=MUTED,
            spaceAfter=24,
        )
    )
    base.add(
        ParagraphStyle(
            name="BodyNice",
            fontName="Helvetica",
            fontSize=9.8,
            leading=13.2,
            textColor=colors.HexColor("#111827"),
            spaceAfter=7,
            alignment=TA_LEFT,
        )
    )
    base.add(
        ParagraphStyle(
            name="H1Nice",
            fontName="Helvetica-Bold",
            fontSize=15,
            leading=18,
            textColor=BLUE,
            spaceBefore=10,
            spaceAfter=6,
        )
    )
    base.add(
        ParagraphStyle(
            name="H2Nice",
            fontName="Helvetica-Bold",
            fontSize=12.4,
            leading=15,
            textColor=MID_BLUE,
            spaceBefore=8,
            spaceAfter=5,
        )
    )
    base.add(
        ParagraphStyle(
            name="Caption",
            fontName="Helvetica-Oblique",
            fontSize=8.3,
            leading=10,
            textColor=MUTED,
            alignment=TA_CENTER,
            spaceBefore=2,
            spaceAfter=9,
        )
    )
    base.add(
        ParagraphStyle(
            name="Small",
            fontName="Helvetica",
            fontSize=7.4,
            leading=9.4,
            textColor=colors.HexColor("#111827"),
        )
    )
    base.add(
        ParagraphStyle(
            name="SmallCenter",
            fontName="Helvetica",
            fontSize=7.4,
            leading=9.4,
            alignment=TA_CENTER,
            textColor=colors.HexColor("#111827"),
        )
    )
    base.add(
        ParagraphStyle(
            name="TableHead",
            fontName="Helvetica-Bold",
            fontSize=7.2,
            leading=8.8,
            alignment=TA_CENTER,
            textColor=DARK_BLUE,
        )
    )
    base.add(
        ParagraphStyle(
            name="CalloutTitle",
            fontName="Helvetica-Bold",
            fontSize=10,
            leading=12,
            textColor=MID_BLUE,
            spaceAfter=4,
        )
    )
    return base


def p(text, style):
    return Paragraph(text, style)


def header_footer(canvas, doc):
    canvas.saveState()
    width, height = letter
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(MUTED)
    if doc.page > 1:
        canvas.drawString(0.82 * inch, height - 0.48 * inch, "CloudMorph Air Hockey - Project Part 2")
        canvas.setStrokeColor(BORDER)
        canvas.line(0.82 * inch, height - 0.55 * inch, width - 0.82 * inch, height - 0.55 * inch)
    canvas.drawRightString(width - 0.82 * inch, 0.42 * inch, str(doc.page))
    canvas.restoreState()


def image_flowable(path: Path, width=6.55 * inch):
    return RLImage(str(path), width=width, height=width * 0.5)


def chart_flowable(path: Path, width=6.35 * inch):
    return RLImage(str(path), width=width, height=width * 0.5625)


def make_table(headers, rows, widths, st, font_size=7.4, center_cols=None):
    center_cols = center_cols or set()
    data = []
    header_row = [p(str(h), st["TableHead"]) for h in headers]
    data.append(header_row)
    for row in rows:
        out = []
        for i, value in enumerate(row):
            style = st["SmallCenter"] if i in center_cols else st["Small"]
            out.append(p(str(value), style))
        data.append(out)
    table = Table(data, colWidths=[w * inch for w in widths], hAlign="CENTER", repeatRows=1)
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), HEADER),
                ("GRID", (0, 0), (-1, -1), 0.35, BORDER),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("LEFTPADDING", (0, 0), (-1, -1), 5),
                ("RIGHTPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    return table


def callout(title, text, st):
    tbl = Table(
        [[p(title, st["CalloutTitle"]), p(text, st["BodyNice"])]],
        colWidths=[1.35 * inch, 5.0 * inch],
        hAlign="CENTER",
    )
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), LIGHT),
                ("BOX", (0, 0), (-1, -1), 0.6, BORDER),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("TOPPADDING", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                ("LEFTPADDING", (0, 0), (-1, -1), 9),
                ("RIGHTPADDING", (0, 0), (-1, -1), 9),
            ]
        )
    )
    return tbl


def build_story(st, data, imgs):
    story = []

    story.append(Spacer(1, 0.55 * inch))
    story.append(p("CS 450 - Project Part 2", st["CoverKicker"]))
    story.append(p("CloudMorph Air Hockey", st["CoverTitle"]))
    story.append(p("Local and AWS performance evaluation for a server-side tournament workload", st["CoverSubtitle"]))
    story.append(Spacer(1, 0.15 * inch))
    story.append(p("<b>Prepared for:</b> CS 450, 2026 Spring", st["BodyNice"]))
    story.append(p("<b>Team:</b> Arda Dildar Senol, Arda Akdogan, Huseyin Ziyadanoglu, Gokalp Sagnak", st["BodyNice"]))
    story.append(Spacer(1, 0.15 * inch))
    story.append(p("<b>Project path:</b>", st["BodyNice"]))
    story.append(p(str(ROOT).replace("\\", "\\\\").replace("&", "&amp;"), st["Small"]))
    story.append(Spacer(1, 0.22 * inch))
    story.append(
        callout(
            "Report focus",
            "Server-side headless simulation, round-robin stress testing, local Docker baselines, AWS EC2 measurements, and the interpretation of sequential versus parallel scaling.",
            st,
        )
    )
    story.append(PageBreak())

    story.append(p("Abstract", st["H1Nice"]))
    story.append(
        p(
            "This report presents the second stage of the CloudMorph Air Hockey project, where the original browser-based game was extended into a scalable tournament platform and evaluated as a cloud gaming workload. The central workload parameter is the number of bots in a round-robin tournament. Because the number of matches follows M = n(n - 1) / 2, small increases in bot count create much larger CPU-bound workloads. The backend was extended with a headless physics simulation, tournament orchestration, metrics collection, sequential execution, and worker-thread parallel execution.",
            st["BodyNice"],
        )
    )
    story.append(
        p(
            "The measurements show that cloud deployment is not automatically faster than local execution. AWS t3.medium, a burstable 2-vCPU instance, did not provide useful parallel speedup under sustained CPU pressure. In contrast, AWS c7i.4xlarge, a 16-vCPU compute instance, reached the strongest parallel result and completed n = 1100 bots under the 60-second threshold. The main conclusion is that cloud benefit appears when the instance type matches the workload.",
            st["BodyNice"],
        )
    )

    story.append(p("1. Introduction", st["H1Nice"]))
    story.append(
        p(
            "Cloud gaming systems require more than a playable interface. They also need deployment structure, reliable backend services, and measurable behavior under increasing load. In Part 1, the project was framed as a transformation of an existing Air Hockey game into a cloud-scalable tournament system. Part 2 completes that direction by moving tournament execution to the server side and using the tournament itself as a repeatable performance workload.",
            st["BodyNice"],
        )
    )
    story.append(
        p(
            "Round-robin tournaments give the project a clear scaling axis: botCount. The formula M = n(n - 1) / 2 links the input parameter directly to the number of simulated matches. This lets the report compare local Docker and AWS environments using tournament completion time, average match time, CPU pressure, memory usage, and the largest bot count that remains practical.",
            st["BodyNice"],
        )
    )

    story.append(p("2. System Implementation", st["H1Nice"]))
    story.append(
        p(
            "The project keeps the original frontend experience while adding a server-side tournament engine for measurement. The frontend remains a browser-based HTML5 Canvas game served through Nginx. The backend is a Node.js and Express service that exposes endpoints for score storage, tournament execution, benchmarking, health checks, and metrics.",
            st["BodyNice"],
        )
    )
    implementation_rows = [
        ["backend/server.js", "Express API server; exposes /api/tournament/run, /api/benchmark, /api/metrics, and /api/health."],
        ["backend/tournament.js", "TournamentOrchestrator; creates pairings, runs sequential or parallel tournaments, calculates standings and champion."],
        ["backend/simulation.js", "Headless air hockey physics engine ported from the browser game for server-side execution."],
        ["backend/metrics.js", "MetricsCollector; records latency, tournament timing, CPU sampling, and system summaries."],
        ["backend/stress-test.js", "Stress-test runner; increases botCount until timeout, memory limit, or exception."],
        ["backend/match-worker.js", "Worker-thread match runner used by parallel tournament mode."],
    ]
    story.append(make_table(["File", "Role in Part 2"], implementation_rows, [1.55, 4.8], st))
    story.append(Spacer(1, 7))
    story.append(KeepTogether([image_flowable(imgs["arch"]), p("Figure 1. System architecture used for local and cloud tournament evaluation.", st["Caption"])]))

    story.append(p("3. Tournament Model and Parameters", st["H1Nice"]))
    story.append(
        p(
            "Each tournament uses a round-robin model: every bot plays every other bot exactly once. With n bots, the system simulates M = n(n - 1) / 2 matches. This formula is the reason the same application becomes a useful stress-test target; n = 100 requires 4,950 matches, while n = 1100 requires 604,450 matches.",
            st["BodyNice"],
        )
    )
    parameter_rows = [
        ["BOARD_WIDTH", "770 px", "Simulation rink width."],
        ["BOARD_HEIGHT", "520 px", "Simulation rink height."],
        ["GOAL_HEIGHT", "190 px", "Goal opening used by the physics engine."],
        ["MAX_SCORE", "7", "A match ends when one bot reaches seven goals."],
        ["MAX_FRAMES", "30,000", "Safety cap that prevents infinite matches."],
        ["maxSpeed", "3.0 to 6.5", "Bot speed range from weakest to strongest."],
        ["acceleration", "0.20 to 0.50", "Controls paddle movement response."],
        ["reactionDelay", "12 to 1 frames", "Lower delay means stronger bot reaction."],
        ["accuracy", "35 to 4", "Lower error range means stronger bot aim."],
    ]
    story.append(make_table(["Parameter", "Value / Range", "Meaning"], parameter_rows, [1.45, 1.2, 3.7], st, center_cols={1}))
    metric_rows = [
        ["botCount", "Input workload size."],
        ["matchCount", "Derived workload size using M = n(n - 1) / 2."],
        ["totalMs", "Total tournament wall-clock time."],
        ["avgMatchMs, minMatchMs, maxMatchMs", "Per-match timing behavior."],
        ["cpuUserMs, cpuSystemMs, cpuPercent", "CPU pressure recorded in local runs."],
        ["heapMB, rssMB", "JavaScript heap and resident memory usage."],
        ["avg latency, p95 latency", "API-level response timing collected by middleware."],
    ]
    story.append(make_table(["Metric", "Use in evaluation"], metric_rows, [2.3, 4.05], st))

    story.append(p("4. Deployment and Evaluation Pipeline", st["H1Nice"]))
    story.append(
        p(
            "The local environment uses Docker Compose with two containers: a frontend Nginx container and a backend Node.js container. The frontend is exposed through port 8081 in local testing, while the backend API uses port 3000. The repository also contains AWS ECS/Fargate deployment assets, including ECR repository setup, an ECS task definition, CloudWatch log configuration, awsvpc networking, a security group, and a Fargate task definition with 512 CPU units and 1024 MB memory.",
            st["BodyNice"],
        )
    )
    story.append(
        callout(
            "Deployment note",
            "The measured cloud stress-test results in this report come from AWS EC2 instances, not from ECS/Fargate. ECS/Fargate was prepared in the repository, but the actual Part 2 measurements were executed on EC2 because the lab/account environment restricted parts of the ECS/ECR workflow and larger instance choices.",
            st,
        )
    )
    story.append(Spacer(1, 6))
    story.append(KeepTogether([image_flowable(imgs["pipeline"]), p("Figure 2. Stress-test pipeline used for local Docker and AWS EC2 measurements.", st["Caption"])]))

    story.append(p("5. Experimental Setup", st["H1Nice"]))
    setup_rows = []
    for k in ["local_seq", "local_par16", "aws_t3_seq", "aws_t3_par2", "aws_c7i_seq", "aws_c7i_par16"]:
        ds = data[k]
        setup_rows.append([ds["environment"], ds["mode"], ds["workers"], ds["cpu"], ds["ram"]])
    story.append(make_table(["Environment", "Mode", "Wkrs", "CPU", "RAM"], setup_rows, [1.38, 0.75, 0.55, 2.35, 1.32], st, center_cols={1, 2}))
    story.append(
        p(
            "The main threshold was 60 seconds. A run is considered practical if the tournament completes below this threshold. The first timeout or exception after a successful run is treated as the tested limit for that environment and mode.",
            st["BodyNice"],
        )
    )

    story.append(p("6. Results", st["H1Nice"]))
    capacity_rows, speed_rows = build_summary_tables(data)
    story.append(make_table(["Environment", "Mode", "Wkrs", "Max OK n", "Matches at max OK", "Time", "Next limit"], capacity_rows, [1.35, 0.68, 0.48, 0.68, 1.05, 0.72, 1.39], st, center_cols={1, 2, 3, 4, 5, 6}))
    story.append(Spacer(1, 6))
    story.append(KeepTogether([chart_flowable(imgs["capacity"]), p("Figure 3. Maximum tested bot count completed under the 60-second threshold.", st["Caption"])]))
    story.append(
        p(
            "The capacity table shows the clearest difference between instance classes. Local sequential execution reached n = 500 under the threshold, and local 16-worker parallel mode reached n = 900. AWS t3.medium reached only n = 300 in both sequential and 2-worker modes. AWS c7i.4xlarge reached n = 300 sequentially, but its 16-worker parallel run reached n = 1100, the strongest result in the uploaded measurements.",
            st["BodyNice"],
        )
    )

    resource_rows = build_resource_rows(data)
    story.append(p("Resource usage summary", st["H2Nice"]))
    story.append(
        make_table(
            ["Run", "Mode / wkrs", "Max OK n", "CPU usage %", "Peak heap MB", "Peak RSS MB", "Cache / buffer"],
            resource_rows,
            [0.95, 0.88, 0.62, 0.8, 0.85, 0.82, 1.43],
            st,
            center_cols={1, 2, 3, 4, 5, 6},
        )
    )
    story.append(
        p(
            "CPU percentage is reported as an aggregate process value in the local reconstructed CSVs, so parallel runs can exceed 100 percent because multiple worker threads consume multiple cores. For AWS c7i rows, CPU usage comes from the attached CloudWatch CPUUtilization export and is marked as CW avg. Peak heap and RSS represent Node.js process memory. Cache or OS buffer usage was not directly instrumented by the project scripts, and the uploaded AWS stress-test CSVs contain timing fields but not memory fields.",
            st["BodyNice"],
        )
    )

    story.append(make_table(["Environment", "Sequential time at n=300", "Parallel time at n=300", "Speedup"], speed_rows, [1.8, 1.55, 1.55, 1.0], st, center_cols={1, 2, 3}))
    story.append(Spacer(1, 6))
    story.append(KeepTogether([chart_flowable(imgs["speedup"]), p("Figure 4. Parallel speedup at n = 300 for local and AWS environments.", st["Caption"])]))
    story.append(
        p(
            "The n = 300 comparison explains why instance type matters. Local Docker improved from 21.35 s sequentially to 5.00 s with 16 workers, a 4.27x speedup. AWS t3.medium did not improve; the 2-worker result was slightly slower than sequential execution. AWS c7i.4xlarge improved from 27.60 s sequentially to 3.44 s with 16 workers, an 8.02x speedup.",
            st["BodyNice"],
        )
    )
    story.append(PageBreak())
    story.append(KeepTogether([chart_flowable(imgs["local_chart"]), p("Figure 5. Local Docker scaling results across increasing tournament sizes.", st["Caption"])]))
    story.append(KeepTogether([chart_flowable(imgs["aws_chart"]), p("Figure 6. AWS EC2 scaling results across burstable and dedicated compute instances.", st["Caption"])]))
    story.append(KeepTogether([chart_flowable(imgs["memory"]), p("Figure 7. Local heap growth during sequential and 16-worker stress tests.", st["Caption"])]))

    detailed_rows = []
    for k in ["local_seq", "local_par16", "aws_t3_seq", "aws_t3_par2", "aws_c7i_seq", "aws_c7i_par16"]:
        ds = data[k]
        for r in ds["rows"]:
            if r["botCount"] in (100, 300, 500, 900, 1100, 1300):
                detailed_rows.append(
                    [
                        ds["short"],
                        str(r["botCount"]),
                        fmt_num(r["matchCount"]),
                        fmt_seconds(r["totalMs"]),
                        f"{r['avgMatchMs']:.2f}" if r["avgMatchMs"] is not None else "-",
                        r["status"],
                    ]
                )
    story.append(p("Selected detailed stress-test rows", st["H2Nice"]))
    story.append(make_table(["Run", "n", "Matches", "Total time", "Avg match ms", "Status"], detailed_rows, [1.22, 0.38, 1.03, 0.92, 0.92, 1.88], st, center_cols={1, 2, 3, 4, 5}))

    story.append(p("7. Discussion", st["H1Nice"]))
    story.append(
        p(
            "The results support three main observations. First, cloud execution is not automatically faster. AWS t3.medium is a burstable instance, so sustained CPU-heavy work can lose the benefit of short-term CPU burst capacity. For this project, that meant parallel workers added overhead without meaningful throughput gain.",
            st["BodyNice"],
        )
    )
    story.append(
        p(
            "Second, the tournament workload is strongly CPU-bound. Memory grew with n, especially in the larger local parallel run, but the practical limit appeared mostly through total tournament time and CPU saturation. The average match time stayed small, while total time grew rapidly because the number of matches grew quadratically.",
            st["BodyNice"],
        )
    )
    story.append(
        p(
            "Third, cloud advantage appears when the workload can use real sustained parallel compute. The c7i.4xlarge parallel run completed n = 1100 under 60 seconds and completed n = 900 in 30.14 s. The local 16-worker run completed n = 900 in 42.78 s. This means c7i achieved about 1.42x the throughput at that workload and about 30 percent lower wall-clock time.",
            st["BodyNice"],
        )
    )

    story.append(p("8. Limitations", st["H1Nice"]))
    limitations = [
        "The AWS results are EC2 measurements, while ECS/Fargate remains a prepared deployment path in the repository.",
        "The AWS t3.medium instance is burstable, so its sustained CPU behavior is not equivalent to dedicated compute.",
        "The simulation includes randomness, so repeated tournaments may differ slightly in champion and match timing.",
        "The local and cloud machines have different CPU generations, memory sizes, and virtualization behavior.",
        "Autoscaling and multi-instance load balancing were not evaluated in these stress tests.",
        "The AWS CSVs do not include the same CPU and memory fields as the local reconstructed files.",
    ]
    for item in limitations:
        story.append(p("- " + item, st["BodyNice"]))

    story.append(p("9. Conclusion", st["H1Nice"]))
    story.append(
        p(
            "Part 2 transformed CloudMorph Air Hockey from a mostly browser-side game into a measurable cloud gaming workload. The backend can now run headless tournaments, expose benchmark and metrics APIs, execute sequential or parallel simulations, and produce CSV/JSON stress-test results. The main evaluation result is nuanced: AWS budget compute did not outperform the local machine, but AWS dedicated compute showed strong parallel scaling. For future work, the next natural step is to deploy the same measurement path behind ECS/Fargate or an autoscaled service, then compare not only single-task speed but also multi-user service capacity.",
            st["BodyNice"],
        )
    )

    story.append(p("Appendix A. Data Sources", st["H1Nice"]))
    source_rows = []
    for ds in DATASETS:
        source_rows.append([ds["short"], ds["mode"], str(ds["file"]).replace("\\", "\\\\")])
    story.append(make_table(["Label", "Mode", "CSV path"], source_rows, [1.1, 0.75, 4.5], st))
    story.append(p("Repository path: " + str(ROOT).replace("\\", "\\\\"), st["Small"]))

    return story


def main():
    data = load_data()
    imgs = make_images(data)
    st = styles()
    doc = SimpleDocTemplate(
        str(PDF_PATH),
        pagesize=letter,
        rightMargin=0.78 * inch,
        leftMargin=0.78 * inch,
        topMargin=0.74 * inch,
        bottomMargin=0.65 * inch,
        title="CloudMorph Project Part 2 Report",
        author="CS450 Project Team",
    )
    story = build_story(st, data, imgs)
    doc.build(story, onFirstPage=header_footer, onLaterPages=header_footer)
    print(PDF_PATH)


if __name__ == "__main__":
    main()
