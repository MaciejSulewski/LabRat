from glob import glob

from setuptools import find_packages, setup

package_name = 'micromouse_core'

setup(
    name=package_name,
    version='0.1.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages', ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        ('share/' + package_name + '/mazes', glob('mazes/*.txt')),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='MaciejSulewski',
    maintainer_email='233638465+MaciejSulewski@users.noreply.github.com',
    description='Maze model, algorithms and offline runner for LabRat, without ROS nodes.',
    license='MIT',
    extras_require={'test': ['pytest']},
    entry_points={'console_scripts': ['solve = micromouse_core.solve:main']},
)
