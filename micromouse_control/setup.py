from setuptools import find_packages, setup

package_name = 'micromouse_control'

setup(
    name=package_name,
    version='0.1.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages', ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='MaciejSulewski',
    maintainer_email='233638465+MaciejSulewski@users.noreply.github.com',
    description='Motion control of LabRat.',
    license='MIT',
    extras_require={'test': ['pytest']},
    entry_points={'console_scripts': ['motion = micromouse_control.motion:main',
                                      'referee = micromouse_control.referee:main',
                                      'navigator = micromouse_control.navigator:main']},
)
