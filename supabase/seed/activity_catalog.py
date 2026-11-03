CS = ["CSE", "IT"]

# (code, title, hours, dept_codes or None, description, [(skill code, weight 0..1), ...])
PROJECTS = [
    # ---- CSE / IT ----
    ("proj_rest_api", "Build a REST API backed by a database", 24, CS,
     "Design a small service with a relational schema, CRUD endpoints, input validation and basic tests. "
     "Document it and present a short demo.",
     [("databases", .5), ("web_dev", .5), ("sw_eng", .3), ("oop", .3), ("testing", .2)]),
    ("proj_algo_visualiser", "Algorithm and data-structure visualiser", 18, CS,
     "Implement core data structures and sorting/graph algorithms from scratch and build a small visual "
     "tool that shows each step, with complexity notes.",
     [("data_structures", .6), ("algorithms", .5), ("prog_fund", .3), ("oop", .2)]),
    ("proj_ml_model", "Train and evaluate a prediction model", 20, CS,
     "Pick a public dataset, clean it, train two models, compare them with proper validation and write up "
     "what the results do and do not show.",
     [("ml", .6), ("mathematics", .2), ("analytical_thinking", .4), ("prog_fund", .2), ("databases", .2)]),
    ("proj_cloud_service", "Deploy and secure a small cloud service", 22, CS,
     "Containerise a small application, deploy it to a free cloud tier, configure networking and access "
     "control, and document the security decisions.",
     [("cloud", .5), ("networks", .4), ("security", .4), ("operating_systems", .3)]),
    ("proj_test_suite", "Test automation suite for an existing application", 14, CS,
     "Write unit and integration tests for an open-source or classroom project, measure coverage and "
     "report defects found.",
     [("testing", .6), ("sw_eng", .4), ("prog_fund", .2)]),
    # ---- EEE ----
    ("proj_dcdc", "Design and simulate a DC-DC converter", 20, ["EEE"],
     "Specify, design and simulate a buck or boost converter, then compare simulated and calculated "
     "efficiency and ripple.",
     [("power_electronics", .6), ("circuits", .4), ("analog_elec", .3), ("control_systems", .2)]),
    ("proj_mcu_sensing", "Microcontroller-based sensing system", 20, ["EEE"],
     "Build a sensor-to-display system on a microcontroller with calibration and a short measurement report.",
     [("microcontrollers", .6), ("instrumentation", .4), ("prog_fund", .3), ("circuits", .2)]),
    ("proj_distribution", "Model a small power-distribution network", 18, ["EEE"],
     "Model a feeder with several loads, run load-flow studies and discuss voltage drop and losses.",
     [("power_systems", .5), ("electrical_machines", .3), ("circuits", .3)]),
    ("proj_controller", "Closed-loop controller design and tuning", 18, ["EEE"],
     "Model a plant, design a PID or lead-lag controller, and show the response before and after tuning.",
     [("control_systems", .6), ("mathematics", .2), ("analytical_thinking", .3), ("instrumentation", .2)]),
    # ---- ECE ----
    ("proj_fpga", "FPGA digital design: a small processor block", 22, ["ECE"],
     "Design, simulate and synthesise a small datapath in HDL with a testbench and timing report.",
     [("digital_design", .6), ("vlsi", .4), ("embedded", .3)]),
    ("proj_datalogger", "Embedded data logger with sensors", 18, ["ECE"],
     "Build a low-power logger with sensors and storage, and document the firmware structure.",
     [("embedded", .6), ("digital_design", .2), ("prog_fund", .3), ("analog_elec", .2)]),
    ("proj_dsp_filter", "Software filter design and spectrum analysis", 18, ["ECE"],
     "Design FIR and IIR filters, apply them to a recorded signal and analyse the spectrum before and after.",
     [("dsp", .6), ("signals", .5), ("comm_systems", .2)]),
    ("proj_link_budget", "Antenna and link-budget study", 14, ["ECE"],
     "Compute a wireless link budget, compare two antenna types and discuss the assumptions.",
     [("antennas", .5), ("comm_systems", .4), ("em_theory", .4)]),
    # ---- MECH ----
    ("proj_stress", "Design a component and run a stress analysis", 22, ["MECH"],
     "Model a component in CAD, define loads and constraints, run FEA and iterate the design for safety factor.",
     [("machine_design", .5), ("fea", .5), ("strength", .4), ("cad_cam", .4)]),
    ("proj_cam_plan", "From CAD model to manufacturing plan", 18, ["MECH"],
     "Take a part model through process selection, toolpath planning and a costed process sheet.",
     [("cad_cam", .5), ("manufacturing", .6), ("machine_design", .2)]),
    ("proj_thermal", "Thermal system performance study", 18, ["MECH"],
     "Analyse a heat-exchanger or cycle, compute efficiency and discuss sources of loss.",
     [("thermo", .5), ("heat_transfer", .5), ("fluids", .3)]),
    ("proj_fluid_exp", "Fluid-flow experiment and report", 14, ["MECH"],
     "Plan and run a flow experiment, analyse the data and write a short technical report.",
     [("fluids", .5), ("thermo", .2), ("analytical_thinking", .3), ("comm_written", .2)]),
    # ---- all departments ----
    ("proj_team_capstone", "Team capstone with documentation and a demo", 24, None,
     "Work in a small team on a real problem: plan the work, divide roles, keep a log, deliver a demo and a "
     "written report, and reflect on how the team worked.",
     [("teamwork", .5), ("leadership", .3), ("comm_written", .4), ("comm_verbal", .3),
      ("time_mgmt", .3), ("problem_solving", .3)]),
    ("proj_tech_talk", "Technical talk and written summary", 8, None,
     "Prepare and give a 10-minute talk on a technical topic, then write a one-page summary of the questions "
     "you received.",
     [("comm_verbal", .6), ("comm_written", .5), ("learning_agility", .2)]),
]

PRACTICE_TEXT = {
    "technical": ("Work through graded exercises and past assessment questions on {name}, then re-attempt "
                  "the ones you got wrong without notes."),
    "cognitive": ("Solve a set of increasingly open-ended problems that need {name}, and write down how you "
                  "approached each one."),
    "professional": ("Practise {name} in a realistic task (a short presentation, a written brief or a group "
                     "exercise) and collect feedback from a faculty member or peer."),
}
PEER_TEXT = ("Meet a peer who is stronger in {name}, or a small group working on the same gap. Explain the "
             "topic to each other and solve one problem together.")
ASSESS_TEXT = ("A short, timed assessment on {name}, scored on the portal's rubric, to measure your current "
               "level before deciding how much to study.")