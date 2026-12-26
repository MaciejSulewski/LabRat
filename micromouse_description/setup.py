from glob import glob

from setuptools import setup

package_name = 'micromouse_description'

setup(
    name=package_name,
    version='0.1.0',
    packages=[],
    data_files=[
        ('share/ament_index/resource_index/packages', ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        ('share/' + package_name + '/config', glob('config/*')),
        ('share/' + package_name + '/urdf', glob('urdf/*')),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='MaciejSulewski',
    maintainer_email='233638465+MaciejSulewski@users.noreply.github.com',
    description='The robot model of LabRat and its sizes.',
    license='MIT',
    extras_require={'test': ['pytest']},
)
