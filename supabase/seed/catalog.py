# Year 1 is common to all departments
COMMON_Y1 = [
    "Engineering Mathematics I",
    "Engineering Physics",
    "Engineering Chemistry",
    "Problem Solving and Python",
    "Engineering Graphics",
]

# 15 courses per department: 5 each for Year 2, Year 3, Year 4 (in that order)
DEPT_COURSES = {
    "CSE": [
        "Data Structures", "Object Oriented Programming", "Digital Logic Design",
        "Discrete Mathematics", "Computer Organization",
        "Design and Analysis of Algorithms", "Operating Systems",
        "Database Management Systems", "Computer Networks", "Theory of Computation",
        "Machine Learning", "Cloud Computing", "Cryptography and Network Security",
        "Software Engineering", "Big Data Analytics",
    ],
    "IT": [
        "Data Structures", "Java Programming", "Digital Electronics",
        "Probability and Statistics", "Computer Architecture",
        "Web Technologies", "Operating Systems", "Database Systems",
        "Computer Networks", "Software Testing",
        "Data Science", "Cloud Services", "Information Security",
        "Mobile Application Development", "Artificial Intelligence",
    ],
    "EEE": [
        "Electric Circuit Analysis", "Electromagnetic Theory", "Analog Electronics",
        "DC Machines and Transformers", "Measurements and Instrumentation",
        "Power System Analysis", "Control Systems", "Induction and Synchronous Machines",
        "Power Electronics", "Microcontrollers",
        "Power System Protection", "Electric Drives", "Renewable Energy Systems",
        "High Voltage Engineering", "Smart Grid",
    ],
    "ECE": [
        "Electronic Devices and Circuits", "Signals and Systems", "Network Analysis",
        "Digital System Design", "Electromagnetic Fields",
        "Analog Circuits", "Digital Signal Processing", "Communication Theory",
        "Microprocessors", "Transmission Lines and Antennas",
        "VLSI Design", "Wireless Communication", "Embedded Systems",
        "Optical Communication", "Radar Engineering",
    ],
    "MECH": [
        "Engineering Thermodynamics", "Fluid Mechanics", "Strength of Materials",
        "Manufacturing Processes", "Kinematics of Machinery",
        "Heat and Mass Transfer", "Dynamics of Machinery", "Design of Machine Elements",
        "Metrology", "Thermal Engineering",
        "CAD/CAM", "Mechatronics", "Finite Element Analysis",
        "Automobile Engineering", "Industrial Engineering",
    ],
}