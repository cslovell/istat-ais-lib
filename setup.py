from setuptools import setup, find_packages

setup(
    name='istatais',
    version='0.1.0',
    author=['Francesco Amato', 'ISTAT'],
    author_email='framato@istat.it',
    description='Ais ISTAT wrapper functions',
    packages=['istatais'],
    install_requires=[
        'pandas>=1.5.0',
        'numpy>=1.22.0',
    ],
    extras_require={
        'viz': [
            'folium>=0.14.0',
            'matplotlib>=3.7.0',
            'ipython>=8.0.0',
            'requests>=2.28.0',
            'h3>=3.7.0,<4.0.0',
        ],
    },
)
